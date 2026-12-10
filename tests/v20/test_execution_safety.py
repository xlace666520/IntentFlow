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



@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="Windows launcher acceptance")
def test_teaching_launcher_check_only_is_read_only(tmp_path):
    import hashlib
    root=Path(__file__).resolve().parents[2]
    # Use an isolated database so unrelated live HTTP logging cannot alter the snapshot.
    data=tmp_path/"readonly-data"
    data.mkdir()
    from intentflow_core.models import database
    engine,_=database("sqlite:///"+(data/"intentflow.db").as_posix())
    engine.dispose()
    def files():
        result={}
        for p in data.rglob("*") if data.exists() else []:
            if not p.is_file(): continue
            try:
                value=hashlib.sha256(p.read_bytes()).hexdigest()
            except PermissionError:
                # A live execution manager locks its first byte on Windows.
                # Check its file metadata without releasing another service's lock.
                stat=p.stat();value=("locked",stat.st_size,stat.st_mtime_ns)
            result[str(p.relative_to(data))]=value
        return result
    before=files()
    result=subprocess.run([shutil.which("powershell.exe"),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",
        str(root/"scripts/start-intentflow.ps1"),"-AutoSetup","-DataDirectory",str(data),"-CheckOnly","-NoBrowser"],capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
    from intentflow_core.release import VERSION
    assert VERSION in result.stdout
    assert "http://127.0.0.1:8880" in result.stdout
    assert files()==before

@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="Windows launcher acceptance")
def test_teaching_launcher_missing_environment_does_not_install_or_create_data(tmp_path):
    root=Path(__file__).resolve().parents[2]
    copied=tmp_path/"scripts/start-intentflow.ps1"
    copied.parent.mkdir()
    copied.write_text((root/"scripts/start-intentflow.ps1").read_text(encoding="utf-8-sig"),encoding="utf-8-sig")
    (tmp_path/"intentflow_core").mkdir()
    shutil.copyfile(root/"intentflow_core/release.py",tmp_path/"intentflow_core/release.py")
    result=subprocess.run([shutil.which("powershell.exe"),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",
        str(copied),"-AutoSetup","-CheckOnly","-NoBrowser"],capture_output=True,text=True,timeout=30)
    assert result.returncode!=0
    assert not (tmp_path/".venv").exists()
    assert not (tmp_path/".intentflow-data").exists()

@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="Windows launcher acceptance")
def test_teaching_launcher_ignores_inherited_database_and_data_location(tmp_path):
    root=Path(__file__).resolve().parents[2]
    outside=tmp_path/"do-not-touch"
    env={**os.environ,"INTENTFLOW_DATA_DIR":str(outside),"INTENTFLOW_DATABASE_URL":"sqlite:///"+(outside/"original.db").as_posix()}
    result=subprocess.run([shutil.which("powershell.exe"),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",
        str(root/"scripts/start-intentflow.ps1"),"-CheckOnly","-NoBrowser"],capture_output=True,text=True,timeout=30,env=env)
    assert result.returncode==0,result.stdout+result.stderr
    assert str(root/".intentflow-data") in result.stdout
    assert not outside.exists()

@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="Windows launcher acceptance")
def test_teaching_launcher_never_stops_existing_listener():
    root=Path(__file__).resolve().parents[2]
    for known in (False,True):
        with socket.socket() as candidate:
            candidate.bind(("127.0.0.1",0));port=candidate.getsockname()[1]
        body='{"application":"IntentFlow","version":"3.2.0"}' if known else 'unrelated service'
        code=("from http.server import BaseHTTPRequestHandler,HTTPServer; import sys; "
            f"BODY={body!r}.encode(); "
            "H=type('H',(BaseHTTPRequestHandler,),{'do_GET':lambda s:(s.send_response(200),s.end_headers(),s.wfile.write(BODY)),"
            "'log_message':lambda *a:None}); HTTPServer(('127.0.0.1',int(sys.argv[1])),H).serve_forever()")
        process=subprocess.Popen([sys._base_executable,"-B","-c",code,str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            until=time.monotonic()+5
            while time.monotonic()<until:
                with socket.socket() as probe:
                    if probe.connect_ex(("127.0.0.1",port))==0:break
                time.sleep(.05)
            result=subprocess.run([shutil.which("powershell.exe"),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",
                str(root/"scripts/start-intentflow.ps1"),"-NoBrowser","-Port",str(port)],capture_output=True,text=True,timeout=30)
            assert result.returncode!=0
            assert "occupied" in result.stderr
            assert process.poll() is None
        finally:
            process.terminate();process.wait(timeout=5)

@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="Windows launcher acceptance")
@pytest.mark.parametrize("case", ["matching", "different-instance", "different-pid"])
def test_existing_teaching_identity_requires_live_pid_and_identity(tmp_path, case):
    import json
    from intentflow_core import startup
    root=Path(__file__).resolve().parents[2]
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1",0));port=candidate.getsockname()[1]
    config=startup.configuration(root,tmp_path/"data",port=port)
    identity={key:config[key] for key in ("root_id","data_id")}
    identity["instance_id"]="fixture-instance"
    code=("from http.server import BaseHTTPRequestHandler,HTTPServer; import os,sys,json; "
        f"I={identity!r}; I['pid']=os.getpid(); "
        "BODY=json.dumps({'status':'ok','application':'IntentFlow','version':'3.2.0','launcher':I}).encode(); "
        "H=type('H',(BaseHTTPRequestHandler,),{'do_GET':lambda s:(s.send_response(200),s.end_headers(),s.wfile.write(BODY)),"
        "'log_message':lambda *a:None}); HTTPServer(('127.0.0.1',int(sys.argv[1])),H).serve_forever()")
    process=subprocess.Popen([sys._base_executable,"-B","-c",code,str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        until=time.monotonic()+5
        while time.monotonic()<until:
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1",port))==0:break
            time.sleep(.05)
        record={**config,**identity,"pid":process.pid,"created":startup.process_created(process.pid)}
        if case=="different-instance": record["instance_id"]="another-instance"
        if case=="different-pid": record["pid"]=99999999
        assert startup.verified_instance(config,record) is (case=="matching")
        # The launcher uses UTF-8 mode; localized netstat headings must not
        # cause a decode error in this exact subprocess environment.
        env={**os.environ,"PYTHONUTF8":"1"}
        checked=subprocess.run([sys.executable,"-B","-c",
            "from intentflow_core.startup import listener_pid; import sys; print(listener_pid(int(sys.argv[1])))",str(port)],
            cwd=root,capture_output=True,text=True,timeout=10,env=env)
        assert checked.returncode==0,checked.stderr
        assert int(checked.stdout.strip())==process.pid
        assert process.poll() is None
    finally:
        process.terminate();process.wait(timeout=5)
