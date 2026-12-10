"""Own setup/data locks, graceful restart and the complete backend process tree."""
from pathlib import Path
import argparse
import json
import os
import secrets
import subprocess
import sys
import time
import uuid
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from intentflow_core.startup import (DEFAULT_PORT, configuration, inspect_instance, lease, process_created,
    read_record, request, stop_existing, verified_instance, write_record, windows_job)


def checked(arguments):
    result = subprocess.run(arguments, cwd=ROOT)
    if result.returncode:
        raise RuntimeError('Startup preparation failed; see the diagnostic above')


def start_backend(config, arguments):
    python = ROOT / '.venv/Scripts/python.exe' if os.name == 'nt' else ROOT / '.venv/bin/python'
    record = {key: config[key] for key in ('root_id', 'data_id', 'port', 'root', 'data', 'logs')}
    record.update(instance_id=uuid.uuid4().hex, token=secrets.token_urlsafe(32),
                  supervisor_pid=os.getpid(), supervisor_created=process_created(os.getpid()))
    env = dict(os.environ, INTENTFLOW_DATA_DIR=config['data'],
        INTENTFLOW_LAUNCHER_DATA_DIR=config['data'], INTENTFLOW_LAUNCHER_ROOT=config['root'],
        INTENTFLOW_LAUNCHER_PORT=str(config['port']), INTENTFLOW_LAUNCHER_TOKEN=record['token'],
        INTENTFLOW_LAUNCHER_INSTANCE=record['instance_id'], PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    env.pop('INTENTFLOW_DATABASE_URL', None)
    env.pop('INTENTFLOW_ALLOW_DATABASE_MIGRATION', None)
    env.pop('INTENTFLOW_ALLOW_REPOSITORY_PATH_REPAIR', None)
    logs = Path(config['logs'])
    logs.mkdir(parents=True, exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW | 0x4 if os.name == 'nt' else 0  # CREATE_SUSPENDED
    with (logs / f"server-{config['port']}.log").open('w', encoding='utf-8') as stdout, \
         (logs / f"server-{config['port']}-error.log").open('w', encoding='utf-8') as stderr:
        process = subprocess.Popen([str(python), '-B', str(ROOT / 'scripts/launcher_backend.py')],
            cwd=ROOT, env=env, stdout=stdout, stderr=stderr, creationflags=flags,
            start_new_session=os.name != 'nt')
        close_job = None
        try:
            if os.name == 'nt':
                # Assign before resuming: even the venv bootstrap's base-Python
                # child belongs to this job. Closing our handle kills descendants.
                close_job = windows_job(process)
                if close_job is None:
                    raise RuntimeError('Cannot establish backend process-tree ownership; refusing startup')
                import ctypes
                from ctypes import wintypes
                resume = ctypes.WinDLL('ntdll').NtResumeProcess
                resume.argtypes = [wintypes.HANDLE]
                resume.restype = ctypes.c_long
                if resume(int(process._handle)) != 0:
                    raise RuntimeError('Cannot resume owned backend')
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"Backend exited; inspect {logs / ('server-' + str(config['port']) + '-error.log')}")
                try:
                    health = request(config['port'])
                    identity = health.get('launcher') or {}
                    diagnostic = {'expected_version': arguments.version, 'actual_version': health.get('version'),
                        'identity_matches': all(identity.get(key) == record[key] for key in ('instance_id', 'root_id', 'data_id'))}
                    if health.get('version') == arguments.version and all(identity.get(key) == record[key]
                            for key in ('instance_id', 'root_id', 'data_id')):
                        record['pid'] = identity['pid']
                        record['created'] = process_created(record['pid'])
                        diagnostic.update(created=record['created'], verified=verified_instance(config, record))
                        if record['created'] and diagnostic['verified']:
                            break
                except (OSError, ValueError) as error:
                    diagnostic = {**locals().get('diagnostic', {}), 'check_error': f'{type(error).__name__}: {error}'}
                time.sleep(.2)
            else:
                raise RuntimeError(f"Backend health/identity check timed out: {locals().get('diagnostic', 'No health response')}")
            write_record(config, record)
            print(f"Ready: http://127.0.0.1:{config['port']}", flush=True)
            print('Keep this window open. Ctrl+C stops this instance and its children.', flush=True)
            if not arguments.no_browser:
                webbrowser.open(f"http://127.0.0.1:{config['port']}")
            return process, record, close_job
        except BaseException:
            if close_job:
                close_job()
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
            raise


def main(arguments):
    config = configuration(ROOT, arguments.data_directory, arguments.log_directory, arguments.port)
    print(f"Data: {config['data']}\nLogs: {config['logs']}", flush=True)
    existing = inspect_instance(config)
    if existing:
        if not arguments.allow_stop_existing:
            if arguments.allow_database_migration:
                raise RuntimeError('Migration on a running instance requires -AllowStopExisting')
            health = request(existing['port'])
            if health['version'] != arguments.version:
                raise RuntimeError('Existing instance version differs; add -AllowStopExisting to restart it')
            print(f"Already running: http://127.0.0.1:{existing['port']} (verified project and data space)", flush=True)
            if not arguments.no_browser:
                webbrowser.open(f"http://127.0.0.1:{existing['port']}")
            return
        stop_existing(config, existing)
    process = record = close_job = None
    with lease(Path(config['data']) / '.startup.lock', timeout=3 if existing else 0):
        # The data lock is retained for the whole backend lifetime. Copies of
        # this source tree selecting the same external directory share this lock.
        with lease(Path(config['state']) / 'setup.lock'):
            inspect_instance(config)  # close the concurrent-start race
            others_running = False
            for path in Path(config['state']).glob('*.json'):
                try:
                    other = json.loads(path.read_text(encoding='utf-8'))
                    other_config = configuration(ROOT, other['data'], other['logs'], other['port'])
                    others_running |= verified_instance(other_config, other)
                except (OSError, ValueError, KeyError):
                    continue
            prepare = ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                '-File', str(ROOT / 'scripts/start-intentflow.ps1'), '-PrepareOnly', '-NoBrowser']
            # Do not mutate shared Python/frontend files under another instance.
            if not others_running:
                for flag in ('auto_setup', 'allow_environment_repair', 'allow_dependency_install', 'allow_web_build'):
                    if getattr(arguments, flag):
                        prepare.append('-' + ''.join(part.title() for part in flag.split('_')))
            # Also refuse migration underneath a standalone/older API server.
            with lease(Path(config['data']) / '.execution.lock'):
                checked(prepare)
                python = str(ROOT / '.venv/Scripts/python.exe')
                prepare_db = [python, '-B', str(ROOT / 'scripts/launcher_probe.py'), 'database',
                    '--data-directory', config['data']]
                if arguments.allow_database_migration:
                    prepare_db.append('--allow-database-migration')
                checked(prepare_db)
                path_probe = [python, '-B', str(ROOT / 'scripts/launcher_probe.py'),
                    'repair-paths' if arguments.auto_setup or arguments.allow_repository_path_repair else 'paths',
                    '--data-directory', config['data']]
                inspected = subprocess.run(path_probe, cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
                print(inspected.stdout, end='', flush=True)
                if inspected.returncode:
                    raise RuntimeError('Repository path inspection/repair failed: ' + inspected.stderr)
                paths = json.loads(inspected.stdout)
                if paths.get('repair_candidates', 0) and not (arguments.auto_setup or arguments.allow_repository_path_repair):
                    raise RuntimeError('Moved repository paths require -AllowRepositoryPathRepair')
                if paths.get('unresolved', 0):
                    print('Warning: missing repository files cannot be recovered by path repair.', flush=True)
            # Root setup lease remains held until identity and health are ready.
            process, record, close_job = start_backend(config, arguments)
        try:
            exit_code = process.wait()
            if exit_code:
                raise RuntimeError(f'Backend exited with code {exit_code}; inspect the selected service logs')
        except KeyboardInterrupt:
            if record:
                try:
                    request(config['port'], '/api/launcher/stop', token=record['token'])
                    process.wait(timeout=12)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
        finally:
            if close_job:
                close_job()
            if process and process.poll() is None:
                process.terminate(); process.wait(timeout=10)
            current = read_record(config)
            if record and current and current.get('instance_id') == record['instance_id']:
                Path(config['record']).unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-directory')
    parser.add_argument('--log-directory')
    parser.add_argument('--port', type=int, default=DEFAULT_PORT)
    parser.add_argument('--version', required=True)
    for flag in ('no-browser', 'auto-setup', 'allow-environment-repair', 'allow-dependency-install',
                 'allow-web-build', 'allow-repository-path-repair', 'allow-database-migration', 'allow-stop-existing'):
        parser.add_argument('--' + flag, action='store_true')
    args = parser.parse_args()
    try:
        main(args)
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
