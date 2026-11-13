"""Shared paths, read-only inspection, migration and shutdown authorization."""
from pathlib import Path
import importlib.util
import os
import sqlite3
import threading

import pytest
from fastapi.testclient import TestClient

from intentflow_core import startup
from intentflow_core.models import database, inspect_sqlite_database
from apps.api.main import create_app, ROOT


def load_probe(tmp_path):
    spec = importlib.util.spec_from_file_location('options_probe', ROOT / 'scripts/launcher_probe.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.DATA = tmp_path / 'data'
    return module


def test_explicit_external_directory_and_relative_paths(tmp_path):
    root = tmp_path / 'teaching'
    result = startup.configuration(root, '../external data', '../external logs')
    assert result['data'] == str(tmp_path / 'external data')
    assert result['logs'] == str(tmp_path / 'external logs')
    assert not root.exists() and not Path(result['data']).exists()


@pytest.mark.parametrize('name', ['IntentFlow-V3', 'IntentFlow-V3/.intentflow-data', 'teaching/apps/data', 'teaching/.venv/logs'])
def test_protected_original_and_source_directories_rejected(tmp_path, name):
    with pytest.raises(ValueError, match='protected'):
        startup.configuration(tmp_path / 'teaching', tmp_path / name)


def test_log_directory_change_keeps_instance_record_identity(tmp_path):
    one = startup.configuration(tmp_path / 'teaching', '../data', '../logs-one')
    two = startup.configuration(tmp_path / 'teaching', '../data', '../logs-two')
    assert one['record'] == two['record']
    assert one['logs'] != two['logs']


def test_lease_excludes_concurrent_startup_and_releases(tmp_path):
    path = tmp_path / 'data/.startup.lock'
    with startup.lease(path):
        with pytest.raises(RuntimeError, match='owns this lock'):
            with startup.lease(path):
                pytest.fail('Second owner must not enter')
    with startup.lease(path):
        pass


def test_old_database_inspection_and_explicit_migration(tmp_path):
    probe = load_probe(tmp_path)
    probe.DATA.mkdir()
    db = probe.DATA / 'intentflow.db'
    with sqlite3.connect(db) as connection:
        connection.execute('CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY, name VARCHAR(200), description TEXT, repository TEXT, created_at VARCHAR(50))')
        connection.execute("INSERT INTO projects VALUES ('old', 'Keep me', '', '', '2026-01-01')")
    before = db.read_bytes()
    assert probe.schema()['state'] == 'migration_required'
    assert db.read_bytes() == before
    with pytest.raises(RuntimeError, match='AllowDatabaseMigration'):
        probe.prepare_database()
    assert db.read_bytes() == before
    assert not (probe.DATA / 'backups').exists()
    assert probe.prepare_database(True)['previous_state'] == 'migration_required'
    assert probe.schema()['state'] == 'ready'
    backups = list((probe.DATA / 'backups').glob('*.sqlite'))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as connection:
        assert connection.execute('SELECT name FROM projects').fetchone()[0] == 'Keep me'
        assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT name,source_type FROM projects').fetchone() == ('Keep me', 'blank')


def test_unknown_schema_is_never_migrated_even_with_flag(tmp_path):
    probe = load_probe(tmp_path)
    probe.DATA.mkdir()
    db = probe.DATA / 'intentflow.db'
    with sqlite3.connect(db) as connection:
        connection.execute('CREATE TABLE unrelated (value TEXT)')
    before = db.read_bytes()
    with pytest.raises(RuntimeError, match='no migration'):
        probe.prepare_database(True)
    assert db.read_bytes() == before
    assert not (probe.DATA / 'backups').exists()


def test_read_only_schema_inspection_does_not_create_data(tmp_path):
    assert inspect_sqlite_database(tmp_path / 'missing/intentflow.db')['state'] == 'new'
    assert not (tmp_path / 'missing').exists()


def test_pid_reuse_and_different_data_never_verify(tmp_path, monkeypatch):
    config = startup.configuration(ROOT, tmp_path / 'data')
    record = {**config, 'pid': 123, 'created': 'old', 'instance_id': 'one'}
    monkeypatch.setattr(startup, 'process_created', lambda pid: 'new')
    assert not startup.verified_instance(config, record)
    monkeypatch.setattr(startup, 'process_created', lambda pid: 'old')
    monkeypatch.setattr(startup, 'listener_pid', lambda port: 123)
    monkeypatch.setattr(startup, 'request', lambda *a, **k: {'status': 'ok', 'application': 'IntentFlow',
        'launcher': {key: record[key] for key in ('pid', 'instance_id', 'root_id', 'data_id')}})
    assert startup.verified_instance(config, record)
    other = startup.configuration(ROOT, tmp_path / 'another-data')
    assert not startup.verified_instance(other, record)


def test_stop_endpoint_requires_token_and_refuses_active_work(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    monkeypatch.setenv('INTENTFLOW_LAUNCHER_ROOT', str(ROOT))
    monkeypatch.setenv('INTENTFLOW_LAUNCHER_DATA_DIR', str(data))
    monkeypatch.setenv('INTENTFLOW_LAUNCHER_TOKEN', 'test-secret')
    monkeypatch.setenv('INTENTFLOW_LAUNCHER_INSTANCE', 'test-instance')
    application = create_app(data_root=data)
    stopped = []
    application.state.launcher_shutdown = lambda: stopped.append(True)
    headers = {'X-IntentFlow-Launcher': 'test-secret'}
    try:
        with TestClient(application) as client:
            assert client.post('/api/launcher/stop').status_code == 403
            application.state.launcher_state['active'] = 1
            assert client.post('/api/launcher/stop', headers=headers).status_code == 409
            assert not application.state.launcher_state['draining']
            application.state.launcher_state['active'] = 0
            manager = application.state.execution_manager
            manager.cancel_flags['test-job'] = threading.Event()
            assert client.post('/api/launcher/stop', headers=headers).status_code == 409
            manager.cancel_flags.clear()
            assert client.post('/api/launcher/stop', headers=headers).status_code == 200
            assert stopped == [True]
            assert client.get('/api/projects').status_code == 503
            assert client.get('/api/health').status_code == 200
    finally:
        application.state.engine.dispose()


def test_external_api_data_requires_explicit_launcher_selection(tmp_path, monkeypatch):
    import apps.api.main as main
    root = tmp_path / 'source'
    data = tmp_path / 'external'
    monkeypatch.setattr(main, 'ROOT', root)
    monkeypatch.setenv('INTENTFLOW_DATA_DIR', str(data))
    monkeypatch.delenv('INTENTFLOW_LAUNCHER_ROOT', raising=False)
    with pytest.raises(ValueError, match='DataDirectory'):
        main.create_app()
    assert not data.exists()
    monkeypatch.setenv('INTENTFLOW_LAUNCHER_ROOT', str(root))
    monkeypatch.setenv('INTENTFLOW_LAUNCHER_DATA_DIR', str(data))
    application = main.create_app()
    application.state.engine.dispose()
    assert (data / 'intentflow.db').is_file()


def test_backend_failure_reports_error_and_closes_owned_job(tmp_path, monkeypatch):
    from types import SimpleNamespace
    spec = importlib.util.spec_from_file_location('launcher_run_test', ROOT / 'scripts/launcher_run.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    monkeypatch.setattr(runner, 'ROOT', tmp_path / 'source')
    monkeypatch.setattr(runner, 'inspect_instance', lambda config: None)
    monkeypatch.setattr(runner, 'checked', lambda arguments: None)
    monkeypatch.setattr(runner.subprocess, 'run', lambda *a, **k:
        SimpleNamespace(returncode=0, stdout='{"repair_candidates":0,"unresolved":0}', stderr=''))
    closed = []
    process = SimpleNamespace(wait=lambda **kwargs: 7, poll=lambda: 7)
    monkeypatch.setattr(runner, 'start_backend', lambda config, arguments:
        (process, {'instance_id': 'failed-instance'}, lambda: closed.append(True)))
    arguments = SimpleNamespace(data_directory=None, log_directory=None, port=8879,
        version='3.2.0-teaching.1', allow_stop_existing=False, no_browser=True,
        auto_setup=False, allow_environment_repair=False, allow_dependency_install=False,
        allow_web_build=False, allow_database_migration=False, allow_repository_path_repair=False)
    with pytest.raises(RuntimeError, match='code 7'):
        runner.main(arguments)
    assert closed == [True]
