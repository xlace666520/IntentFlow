"""Safety boundaries for execution, managed specification files and startup policy."""
from pathlib import Path
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

import pytest

from adapters.execution import bounded_run, snapshot
from adapters.git import commit, git
from adapters.speckit import load_file, save_file


def _pid_alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
    import ctypes
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    code = ctypes.c_ulong()
    try:
        return bool(ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def _repo(root):
    root.mkdir()
    (root / "example.py").write_text("VALUE = 1\n", encoding="utf-8")
    git(root, "init")
    git(root, "add", "example.py")
    git(root, "-c", "user.name=Test", "-c", "user.email=test@invalid", "commit", "-m", "fixture")
    return root


def test_bounded_run_reports_success_failure_timeout_cancel_and_start_error(tmp_path, monkeypatch):
    monkeypatch.setenv("INTENTFLOW_SECRET_SHOULD_NOT_LEAK", "secret")
    ok = bounded_run([sys.executable, "-c", "import os; print(os.getenv('INTENTFLOW_SECRET_SHOULD_NOT_LEAK'))"],
                     tmp_path, threading.Event(), allowed_root=tmp_path)
    assert ok["execution_status"] == "FINISHED" and ok["exit_code"] == 0
    assert "secret" not in ok["output"]
    failed = bounded_run([sys.executable, "-c", "raise SystemExit(7)"], tmp_path,
                         threading.Event(), allowed_root=tmp_path)
    assert failed["execution_status"] == "FINISHED" and failed["exit_code"] == 7
    timed = bounded_run([sys.executable, "-c", "import time; time.sleep(10)"], tmp_path,
                        threading.Event(), timeout=.15, allowed_root=tmp_path)
    assert timed["execution_status"] == "TIMEOUT"
    cancel = threading.Event()
    timer = threading.Timer(.1, cancel.set)
    timer.start()
    try:
        cancelled = bounded_run([sys.executable, "-c", "import time; time.sleep(10)"], tmp_path,
                                cancel, allowed_root=tmp_path)
    finally:
        timer.cancel()
    assert cancelled["execution_status"] == "CANCELLED"
    missing = bounded_run([str(tmp_path / "not-a-command")], tmp_path, threading.Event(), allowed_root=tmp_path)
    assert missing["execution_status"] == "START_ERROR" and missing["pid"] is None


def test_bounded_run_limits_output_and_working_directory(tmp_path):
    inside = tmp_path / "inside"
    outside = tmp_path / "outside"
    inside.mkdir()
    outside.mkdir()
    limited = bounded_run([sys.executable, "-c", "print('x' * 200000)"], inside,
                          threading.Event(), allowed_root=inside, output_limit=2048)
    assert limited["execution_status"] == "OUTPUT_LIMIT"
    assert len(limited["output"].encode("utf-8")) <= 2048
    with pytest.raises(ValueError, match="越出允许范围"):
        bounded_run([sys.executable, "-c", "pass"], outside, threading.Event(), allowed_root=inside)
    with pytest.raises(FileNotFoundError):
        bounded_run([sys.executable, "-c", "pass"], tmp_path / "missing", threading.Event())


def test_bounded_run_timeout_cleans_up_child_process(tmp_path):
    code = (
        "import subprocess,sys,time; "
        "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); "
        "print(p.pid, flush=True); time.sleep(30)"
    )
    result = bounded_run([sys.executable, "-c", code], tmp_path, threading.Event(),
                         timeout=.3, allowed_root=tmp_path)
    assert result["execution_status"] == "TIMEOUT"
    child_pid = int(result["output"].strip().splitlines()[0])
    for _ in range(30):
        if not _pid_alive(child_pid):
            break
        time.sleep(.05)
    assert not _pid_alive(child_pid)


def test_snapshot_is_bounded_atomic_and_refuses_overwrite(tmp_path, monkeypatch):
    root = _repo(tmp_path / "repo")
    allowed = tmp_path / "snapshots"
    allowed.mkdir()
    destination = allowed / "clean"
    resolved = snapshot(root, commit(root, "HEAD"), destination, allowed_destination_root=allowed)
    assert resolved == commit(root, "HEAD")
    assert (destination / "example.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    with pytest.raises(FileExistsError):
        snapshot(root, resolved, destination, allowed_destination_root=allowed)
    with pytest.raises(ValueError, match="越出允许范围"):
        snapshot(root, resolved, tmp_path / "outside", allowed_destination_root=allowed)

    import adapters.execution as execution
    original = execution.zipfile.ZipFile.extractall
    def fail_after_extract(bundle, target):
        original(bundle, target)
        raise OSError("injected publication failure")
    monkeypatch.setattr(execution.zipfile.ZipFile, "extractall", fail_after_extract)
    failed = allowed / "failed"
    with pytest.raises(OSError, match="injected"):
        snapshot(root, resolved, failed, allowed_destination_root=allowed)
    assert not failed.exists()
    assert not list(allowed.glob(".failed.partial-*"))


def test_speckit_file_bridge_is_bounded_atomic_and_protects_overwrite(tmp_path):
    root = tmp_path / "specs"
    root.mkdir()
    target = save_file(root, "feature/spec.md", "# first\n")
    assert load_file(root, "feature/spec.md") == "# first\n"
    with pytest.raises(FileExistsError):
        save_file(root, "feature/spec.md", "# second\n")
    save_file(root, "feature/spec.md", "# second\n", overwrite=True)
    assert target.read_text(encoding="utf-8") == "# second\n"
    for unsafe in ("../outside.md", str((tmp_path / "absolute.md").resolve()), "feature/data.json"):
        with pytest.raises(ValueError):
            save_file(root, unsafe, "unsafe")

    def fail_publish(staging, destination, overwrite):
        raise OSError("injected publication failure")
    with pytest.raises(OSError, match="injected"):
        save_file(root, "feature/failed.md", "partial", publisher=fail_publish)
    assert not (root / "feature/failed.md").exists()
    assert not list((root / "feature").glob(".failed.md.partial-*"))


@pytest.mark.skipif(shutil.which("powershell.exe") is None and shutil.which("pwsh.exe") is None,
                    reason="PowerShell is unavailable")
def test_startup_policy_requires_explicit_authorization(tmp_path):
    source = Path(__file__).resolve().parents[2] / "start-intentflow.ps1"
    copied = tmp_path / "start-intentflow.ps1"
    copied.write_text(source.read_text(encoding="utf-8-sig"), encoding="utf-8")
    shell = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    command = (
        f". '{copied}'; "
        "$values = @("
        "(Resolve-StartupAction 'missing-venv' $false),"
        "(Resolve-StartupAction 'broken-venv' $false),"
        "(Resolve-StartupAction 'old-python' $false),"
        "(Resolve-StartupAction 'missing-dependencies' $false),"
        "(Resolve-StartupAction 'stale-build' $false),"
        "(Resolve-StartupAction 'database-upgrade' $false),"
        "(Resolve-StartupAction 'missing-venv' $true),"
        "(Resolve-StartupAction '' $false),"
        "(Resolve-PortPolicy $true $false $true),"
        "(Resolve-PortPolicy $true $true $false),"
        "(Resolve-PortPolicy $true $true $true),"
        "(Resolve-PortPolicy $false $false $false)); "
        "$values -join ','"
    )
    result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", command],
                            capture_output=True, text=True, timeout=20, check=True)
    assert result.stdout.strip() == (
        "BLOCKED,BLOCKED,BLOCKED,BLOCKED,BLOCKED,BLOCKED,AUTHORIZED,READY,"
        "REFUSE_UNKNOWN,USE_EXISTING,STOP_VERIFIED,AVAILABLE"
    )
    script = copied.read_text(encoding="utf-8")
    for switch in ("AllowEnvironmentRepair", "AllowDependencyInstall", "AllowWebBuild",
                   "AllowDatabaseMigration", "AllowRepositoryPathRepair", "AllowStopExisting"):
        assert switch in script
    assert "if ($CheckOnly)" in script

    harness = tmp_path / "missing-environment"
    harness.mkdir()
    harness_script = harness / "start-intentflow.ps1"
    harness_script.write_text(script, encoding="utf-8")
    checked = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-File", str(harness_script),
                              "-CheckOnly", "-NoBrowser", "-Port", "18766"],
                             capture_output=True, text=True, timeout=30)
    assert checked.returncode == 1
    assert not (harness / ".venv").exists()
    assert not (harness / ".intentflow-data").exists()


def test_unified_launcher_only_auto_authorizes_bounded_setup_actions():
    source = Path(__file__).resolve().parents[2] / "start-intentflow.cmd"
    script = source.read_text(encoding="utf-8").lower()

    assert '"%script_dir%start-intentflow.ps1" %setup_args% %*' in script
    for switch in ("-allowenvironmentrepair", "-allowdependencyinstall", "-allowwebbuild",
                   "-allowrepositorypathrepair"):
        assert switch in script
    for switch in ("-allowdatabasemigration", "-allowstopexisting"):
        assert switch not in script
    assert 'if /i "%%~a"=="-checkonly" set "setup_args="' in script


def test_existing_intentflow_is_reopened_in_browser_without_stopping_it():
    script = (Path(__file__).resolve().parents[2] / "start-intentflow.ps1").read_text(
        encoding="utf-8-sig"
    )

    existing_branch = script.split(
        "if (-not (Stop-PreviousIntentFlow $Port $url -AllowStop:$AllowStopExisting)) {", 1
    )[1].split("}", 1)[0]
    assert "Start-Process $url" in existing_branch
    assert "if (-not $NoBrowser)" in existing_branch
    invoke_body = script.split("function Invoke-IntentFlow {", 1)[1]
    assert invoke_body.index("if (-not $CheckOnly -and -not $AllowStopExisting)") < invoke_body.index(
        "$machinePython = Get-MachinePython"
    )
    assert "netstat.exe -ano -p tcp" in script


@pytest.mark.skipif(os.name != "nt" or shutil.which("powershell.exe") is None,
                    reason="Windows PowerShell port policy test")
def test_startup_port_policy_never_stops_unknown_or_unapproved_process(tmp_path):
    source = Path(__file__).resolve().parents[2] / "start-intentflow.ps1"
    copied = tmp_path / "start-intentflow.ps1"
    copied.write_text(source.read_text(encoding="utf-8-sig"), encoding="utf-8")
    shell = shutil.which("powershell.exe")

    def reserve_port():
        with socket.socket() as candidate:
            candidate.bind(("127.0.0.1", 0))
            return candidate.getsockname()[1]

    def server(port, intentflow):
        body = '{"application":"IntentFlow"}' if intentflow else "not intentflow"
        code = (
            "from http.server import BaseHTTPRequestHandler,HTTPServer; import sys; "
            f"BODY={body!r}.encode(); "
            "H=type('H',(BaseHTTPRequestHandler,),{"
            "'do_GET':lambda s:(s.send_response(200),s.send_header('Content-Type','application/json'),"
            "s.end_headers(),s.wfile.write(BODY)),"
            "'log_message':lambda *a:None}); "
            "HTTPServer(('127.0.0.1',int(sys.argv[1])),H).serve_forever()"
        )
        process = subprocess.Popen([sys.executable, "-B", "-c", code, str(port)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        until = time.monotonic() + 5
        while time.monotonic() < until:
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    return process
            time.sleep(.05)
        process.terminate()
        raise AssertionError("test listener did not start")

    processes = []
    try:
        unknown_port = reserve_port()
        unknown = server(unknown_port, False)
        processes.append(unknown)
        refused = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command",
            f". '{copied}'; try {{ Stop-PreviousIntentFlow {unknown_port} 'http://127.0.0.1:{unknown_port}' | Out-Null }} catch {{ exit 23 }}"],
            timeout=20)
        assert refused.returncode == 23 and unknown.poll() is None

        known_port = reserve_port()
        known = server(known_port, True)
        processes.append(known)
        kept = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command",
            f". '{copied}'; $result=Stop-PreviousIntentFlow {known_port} 'http://127.0.0.1:{known_port}'; if ($result -ne $false) {{ exit 24 }}"],
            timeout=20)
        assert kept.returncode == 0 and known.poll() is None

        stopped = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command",
            f". '{copied}'; $result=Stop-PreviousIntentFlow {known_port} 'http://127.0.0.1:{known_port}' -AllowStop; if ($result -ne $true) {{ exit 25 }}"],
            timeout=20)
        known.wait(timeout=5)
        assert stopped.returncode == 0 and known.returncode is not None
        print(f"unknown_pid={unknown.pid} unknown_port={unknown_port} kept=true")
        print(f"intentflow_pid={known.pid} intentflow_port={known_port} stopped_with_explicit_consent=true")
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
