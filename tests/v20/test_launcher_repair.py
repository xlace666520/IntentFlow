"""Launcher repair tests run in temporary directories; no package downloads."""
from pathlib import Path
import hashlib
import importlib.util
import os
import shutil
import subprocess

import pytest

from intentflow_core.models import Project, database
from intentflow_core.projects import rebase_repository_path

ROOT = Path(__file__).resolve().parents[2]
PS = shutil.which('powershell.exe')


def probe_in(root):
    spec = importlib.util.spec_from_file_location('launcher_probe_test', ROOT / 'scripts/launcher_probe.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    probe.ROOT = root
    probe.DATA = root / '.intentflow-data'
    return probe


def run_ps(command):
    result = subprocess.run([PS, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command',
        f". '{ROOT / 'scripts/start-intentflow.ps1'}'; $ErrorActionPreference='Stop'; " + command + '; exit 0'],
        capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def test_path_probe_never_initializes_missing_data(tmp_path):
    probe = probe_in(tmp_path)
    assert probe.paths() == {'repair_candidates': 0, 'unresolved': 0}
    assert probe.repair_paths() == {'repaired': 0}
    assert not probe.DATA.exists()


def test_moved_repository_probe_and_repair_ignore_external_database(tmp_path, monkeypatch):
    probe = probe_in(tmp_path)
    target = probe.DATA / 'repositories/project-a'
    target.mkdir(parents=True)
    url = 'sqlite:///' + (probe.DATA / 'intentflow.db').as_posix()
    engine, factory = database(url)
    with factory.begin() as session:
        session.add_all([
            Project(id='a', name='Moved', repository='Z:/old-root/repositories/project-a'),
            Project(id='b', name='Deleted', repository='Z:/old-root/repositories/deleted'),
            Project(id='c', name='Escape', repository='Z:/old-root/repositories/../../outside'),
        ])
    engine.dispose()
    outside = tmp_path / 'original.db'
    outside.write_bytes(b'original database must remain untouched')
    before = hashlib.sha256(outside.read_bytes()).hexdigest()
    monkeypatch.setenv('INTENTFLOW_DATABASE_URL', 'sqlite:///' + outside.as_posix())
    monkeypatch.setenv('INTENTFLOW_ALLOW_DATABASE_MIGRATION', '1')
    db_before = (probe.DATA / 'intentflow.db').read_bytes()
    assert probe.paths() == {'repair_candidates': 1, 'unresolved': 2}
    assert (probe.DATA / 'intentflow.db').read_bytes() == db_before
    assert probe.repair_paths() == {'repaired': 1, 'repair_candidates': 0, 'unresolved': 2}
    assert hashlib.sha256(outside.read_bytes()).hexdigest() == before
    engine, factory = database(url)
    with factory() as session:
        assert Path(session.get(Project, 'a').repository) == target
        assert session.get(Project, 'b').repository.startswith('Z:')
        assert session.get(Project, 'c').repository.startswith('Z:')
    engine.dispose()


@pytest.mark.parametrize('stored', ['Z:/old/repositories/../outside',
    r'Z:\old\repositories\..\outside', 'Z:/old/repositories/C:/outside', 'Z:/old/repositories/./a'])
def test_path_repair_rejects_escape_segments(tmp_path, stored):
    assert rebase_repository_path(stored, tmp_path / 'repositories') is None


@pytest.mark.skipif(PS is None, reason='Windows launcher')
def test_environment_repair_keeps_backup_and_uses_only_teaching_root(tmp_path):
    old = tmp_path / '.venv'
    old.mkdir()
    (old / 'user-marker.txt').write_text('preserve', encoding='utf-8')
    result = run_ps(f"""
        $teachingRoot='{tmp_path}'; $teachingPython=Join-Path $teachingRoot '.venv\\Scripts\\python.exe';
        function Get-MachinePython {{ return 'mock-python.exe' }}
        function Get-EnvironmentProblem {{ return $null }}
        function Invoke-Checked {{
            param([string]$Executable,[string[]]$CommandArguments)
            Write-Host ($CommandArguments -join '|')
            if ($CommandArguments -contains 'venv') {{ New-Item -ItemType Directory -Path (Join-Path $teachingRoot '.venv') | Out-Null }}
        }}
        Repair-TeachingEnvironment
    """)
    backups = list(tmp_path.glob('.venv.backup-*'))
    assert len(backups) == 1
    assert (backups[0] / 'user-marker.txt').read_text() == 'preserve'
    assert old.is_dir() and not (old / 'user-marker.txt').exists()
    assert '-B|-m|venv|' in result.stdout
    assert '-B|-m|pip|install|-r|' in result.stdout


@pytest.mark.skipif(PS is None, reason='Windows launcher')
def test_system_python_detection_returns_runnable_supported_interpreter():
    # Exercise py.exe/PATH discovery without creating an environment or installing.
    run_ps("$machine=Get-MachinePython; if (-not (Test-Path -LiteralPath $machine)) { exit 47 }; "
           "& $machine -B -c 'import sys; assert sys.version_info >= (3,11)'; if ($LASTEXITCODE -ne 0) { exit 48 }")


@pytest.mark.skipif(PS is None, reason='Windows launcher')
def test_failed_repair_preserves_backup(tmp_path):
    old = tmp_path / '.venv'
    old.mkdir()
    (old / 'marker').write_text('keep')
    run_ps(f"""
        $teachingRoot='{tmp_path}';
        function Get-MachinePython {{ return 'mock-python.exe' }}
        function Invoke-Checked {{ throw 'simulated setup failure' }}
        try {{ Repair-TeachingEnvironment; exit 44 }} catch {{ if ($_.Exception.Message -ne 'simulated setup failure') {{ throw }} }}
    """)
    backups = list(tmp_path.glob('.venv.backup-*'))
    assert len(backups) == 1
    assert (backups[0] / 'marker').read_text() == 'keep'


@pytest.mark.skipif(PS is None, reason='Windows launcher')
def test_frontend_changes_require_new_build(tmp_path):
    web = tmp_path / 'apps/web'
    for directory in ('src', 'public', 'dist'):
        (web / directory).mkdir(parents=True)
    source = web / 'src/main.ts'
    source.write_text('source')
    release = tmp_path / 'intentflow_core/release.py'
    release.parent.mkdir()
    release.write_text('VERSION = "3.4.0"\n')
    dist = web / 'dist/index.html'
    dist.write_text('build')
    os.utime(source, (100, 100)); os.utime(dist, (200, 200))
    os.utime(release, (100, 100))
    run_ps(f"$teachingRoot='{tmp_path}'; if (Test-WebBuildNeeded) {{ exit 41 }}")
    os.utime(source, (300, 300))
    run_ps(f"$teachingRoot='{tmp_path}'; if (-not (Test-WebBuildNeeded)) {{ exit 42 }}")
    source.unlink()
    public = web / 'public/config.json'
    public.write_text('{}')
    run_ps(f"$teachingRoot='{tmp_path}'; if (-not (Test-WebBuildNeeded)) {{ exit 43 }}")
    os.utime(public, (100, 100))
    os.utime(release, (300, 300))
    run_ps(f"$teachingRoot='{tmp_path}'; if (-not (Test-WebBuildNeeded)) {{ exit 44 }}")


@pytest.mark.skipif(PS is None, reason='Windows launcher')
def test_single_cmd_entry_check_only_from_other_directory(tmp_path):
    assert not (ROOT / 'start-teaching.cmd').exists()
    assert not (ROOT / 'start-teaching.ps1').exists()
    assert not (ROOT / 'start-intentflow.ps1').exists()
    result = subprocess.run(['cmd.exe', '/d', '/c', str(ROOT / 'start-intentflow.cmd'), '-CheckOnly', '-NoBrowser'],
        cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Check complete (read-only)' in result.stdout
    assert str(ROOT / '.intentflow-data') in result.stdout
