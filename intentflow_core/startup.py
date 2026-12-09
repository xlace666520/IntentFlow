"""Shared launcher paths, file leases and authenticated instance identity.

This module uses the standard library so it can run before app dependencies
are installed. Inspection never creates directories or instance records.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import socket
import time
import urllib.error
import urllib.request


def canonical(value, root):
    path = Path(value).expanduser()
    return (path if path.is_absolute() else Path(root) / path).resolve()


def fingerprint(path):
    return hashlib.sha256(os.path.normcase(str(Path(path).resolve())).encode()).hexdigest()


def configuration(root, data=None, logs=None, port=8879):
    root = Path(root).resolve()
    data = canonical(data or '.intentflow-data', root)
    logs = canonical(logs, root) if logs else data
    protected = [root.parent / 'IntentFlow-V3']
    protected += [root / name for name in ('.venv', 'apps', 'src', 'intentflow_core',
                                          'adapters', 'examples', 'tests', '.git', '.codex', 'scripts', '.intentflow-launcher')]
    for label, path in [('data', data), ('logs', logs)]:
        if path == root or any(path.is_relative_to(item.resolve()) for item in protected):
            raise ValueError(f'{label} directory is a protected source/original-project location: {path}')
        if path.exists() and not path.is_dir():
            raise ValueError(f'{label} directory is not a directory: {path}')
    for name in ('intentflow.db', 'repositories', 'independent_repositories', 'independent-task-executions',
                 '.intentflow-secrets', 'backups', '.startup.lock', '.execution.lock'):
        if not (data / name).resolve().is_relative_to(data):
            raise ValueError(f'Data child resolves outside selected directory: {name}')
    for name in (f'server-{port}.log', f'server-{port}-error.log'):
        if not (logs / name).resolve().is_relative_to(logs):
            raise ValueError('Log file resolves outside selected directory')
    if not 1024 <= int(port) <= 65535:
        raise ValueError('Port must be between 1024 and 65535')
    state = root / '.intentflow-launcher'
    if not state.resolve().is_relative_to(root):
        raise ValueError('Launcher state resolves outside this project')
    for name in ('setup.lock', fingerprint(data) + '.json'):
        if not (state / name).resolve().is_relative_to(state.resolve()):
            raise ValueError('Launcher state file resolves outside its directory')
    return {'root': str(root), 'data': str(data), 'logs': str(logs), 'port': int(port),
            'root_id': fingerprint(root), 'data_id': fingerprint(data),
            'state': str(state), 'record': str(state / (fingerprint(data) + '.json'))}


@contextmanager
def lease(path, timeout=0):
    """Exclusive process-lifetime lock; never used in CheckOnly mode."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open('a+b')
    try:
        stream.seek(0, 2)
        if not stream.tell():
            stream.write(b'0'); stream.flush()
        stream.seek(0)
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeError(f'Another launcher/service owns this lock: {path}') from None
                time.sleep(.1)
        yield
    finally:
        stream.close()


def process_created(pid):
    """Return OS process creation identity, avoiding PID-reuse ambiguity."""
    try:
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel.OpenProcess.restype = wintypes.HANDLE
            kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = kernel.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return None
            try:
                values = [wintypes.FILETIME() for _ in range(4)]
                if not kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in values)):
                    return None
                return str((values[0].dwHighDateTime << 32) | values[0].dwLowDateTime)
            finally:
                kernel.CloseHandle(handle)
        return Path(f'/proc/{int(pid)}/stat').read_text().rsplit(')', 1)[1].split()[19]
    except (OSError, ValueError):
        return None


def listener_pid(port):
    if os.name != 'nt':
        return None
    import re
    import subprocess
    # netstat's localized headings follow the Windows console code page even
    # when Python runs in UTF-8 mode. Only ASCII address/PID rows are needed.
    table = subprocess.check_output(['netstat.exe', '-ano', '-p', 'tcp'], text=True, encoding='ascii', errors='ignore',
                                    stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
    match = re.search(rf'^\s*TCP\s+\S+:{int(port)}\s+\S+\s+LISTENING\s+(\d+)\s*$', table, re.M)
    return int(match[1]) if match else None


def port_occupied(port):
    with socket.socket() as probe:
        try:
            probe.bind(('127.0.0.1', int(port)))
            return False
        except OSError:
            return True


def request(port, route='/api/health', *, token=None):
    headers = {'X-IntentFlow-Launcher': token} if token else {}
    req = urllib.request.Request(f'http://127.0.0.1:{int(port)}{route}',
        data=b'' if token else None, headers=headers, method='POST' if token else 'GET')
    # Local instance control must not use an inherited HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=3) as response:
        return json.load(response)


def read_record(config):
    try:
        record = json.loads(Path(config['record']).read_text(encoding='utf-8'))
        if record['root_id'] != config['root_id'] or record['data_id'] != config['data_id']:
            return None
        if (not isinstance(record.get('pid'), int) or record['pid'] <= 0
                or not isinstance(record.get('port'), int) or not 1024 <= record['port'] <= 65535
                or not all(isinstance(record.get(key), str) and record[key]
                           for key in ('created', 'instance_id', 'token'))):
            return None
        return record
    except (OSError, ValueError, KeyError):
        return None


def verified_instance(config, record):
    if not record or not record.get('created') or process_created(record.get('pid', 0)) != record.get('created'):
        return False
    if os.name == 'nt' and listener_pid(record['port']) != record['pid']:
        return False
    try:
        health = request(record['port'])
        identity = health.get('launcher') or {}
        return health.get('status') == 'ok' and health.get('application') == 'IntentFlow' and all(
            identity.get(key) == record.get(key) for key in ('instance_id', 'root_id', 'data_id', 'pid')) and (
            record['root_id'] == config['root_id'] and record['data_id'] == config['data_id'])
    except (OSError, ValueError):
        return False


def write_record(config, record):
    target = Path(config['record'])
    temporary = target.with_suffix('.partial-' + record['instance_id'])
    temporary.write_text(json.dumps(record), encoding='utf-8')
    os.replace(temporary, target)


def stop_existing(config, record):
    if not verified_instance(config, record):
        raise RuntimeError('Existing instance could not be verified; no process was stopped')
    try:
        request(record['port'], '/api/launcher/stop', token=record['token'])
    except urllib.error.HTTPError as error:
        if error.code == 409:
            raise RuntimeError('Existing instance is busy; wait for its operations to finish before restarting') from None
        raise RuntimeError('Existing instance refused shutdown; no process was stopped') from None
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process_created(record['pid']) != record['created'] and not port_occupied(record['port']):
            return
        time.sleep(.1)
    raise RuntimeError('Verified instance did not exit gracefully; restart refused')


def inspect_instance(config):
    record = read_record(config)
    matching = verified_instance(config, record)
    if record and process_created(record.get('pid', 0)) == record.get('created') and not matching:
        raise RuntimeError('Recorded service is alive but its identity cannot be verified; refusing changes')
    if port_occupied(config['port']) and not (matching and record['port'] == config['port']):
        raise RuntimeError(f"Port {config['port']} is occupied or unavailable; no process was stopped. Choose another -Port")
    return record if matching else None


def windows_job(process):
    """Own a suspended child and descendants without importing app packages."""
    import ctypes
    from ctypes import wintypes
    class Limits(ctypes.Structure):
        _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
            ('flags', wintypes.DWORD), ('minimum', ctypes.c_size_t), ('maximum', ctypes.c_size_t),
            ('active', wintypes.DWORD), ('affinity', ctypes.c_size_t),
            ('priority', wintypes.DWORD), ('scheduling', wintypes.DWORD)]
    class Extended(ctypes.Structure):
        _fields_ = [('basic', Limits), ('io', ctypes.c_uint64 * 6),
            ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
            ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateJobObjectW(None, None)
    info = Extended()
    info.basic.flags = 0x2000
    if not handle:
        return None
    if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)) or not kernel.AssignProcessToJobObject(handle, int(process._handle)):
        kernel.CloseHandle(handle)
        return None
    return lambda: kernel.CloseHandle(handle)
