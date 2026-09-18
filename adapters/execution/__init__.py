"""Pinned snapshots and bounded test execution; native mode is NOT a sandbox."""
from __future__ import annotations

import importlib.metadata
import io
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

from adapters.git import commit, git, repository
from intentflow_core.behavior import relative_path
from intentflow_core.versioning import digest


def environment(mode="native"):
    packages = sorted((d.metadata.get("Name", ""), d.version) for d in importlib.metadata.distributions())
    return {"python": sys.version.split()[0], "platform": platform.platform(), "dependencies": digest(packages),
            "mode": mode, "container_image": os.environ.get("INTENTFLOW_EXECUTION_IMAGE", "") if mode == "docker" else ""}


def capabilities():
    # No pull or installation is performed. Formal isolation must be provisioned.
    docker = shutil.which("docker")
    image = os.environ.get("INTENTFLOW_EXECUTION_IMAGE", "")
    ready = False
    if docker and "@sha256:" in image:
        try:
            check = subprocess.run([docker, "image", "inspect", image], capture_output=True, timeout=5)
            ready = check.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
    return {"native": {"available": True, "isolated": False, "label": "本机受信项目执行（不是安全沙箱）"},
            "docker": {"available": ready, "isolated": ready, "label": "预配置容器隔离执行",
                       "reason": "" if ready else "未配置已下载、带摘要的 INTENTFLOW_EXECUTION_IMAGE；不会自动安装或拉取"}}


def snapshot(root, ref, destination):
    root = repository(root)
    resolved = commit(root, ref)
    # Bound archive size before allocating it. Only tracked files are executed.
    listing = git(root, "ls-tree", "-rl", resolved)
    total = 0
    for row in listing.splitlines():
        meta = row.split("\t", 1)[0].split()
        if len(meta) >= 4 and meta[3].isdigit():
            total += int(meta[3])
    if total > 20_000_000:
        raise ValueError("首版执行器仅支持受管文件总量不超过 20 MB 的小型项目")
    archive = subprocess.run(["git", "archive", "--format=zip", resolved], cwd=root,
                             capture_output=True, timeout=30, check=True).stdout
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        for entry in bundle.infolist():
            name = entry.filename.rstrip("/")
            relative_path(name)
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError("执行快照不允许符号链接")
            target = (destination / entry.filename).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError("快照路径越界")
        bundle.extractall(destination)
    return resolved


def _command(test, mode):
    path = relative_path(test["content"]["path"], python=True)
    if test["content"].get("framework", "unittest") == "pytest":
        tail = ["-B", "-m", "pytest", "-q", "--", path]
    else:
        parsed = Path(path)
        tail = ["-B", "-m", "unittest", "discover", "-s", parsed.parent.as_posix(), "-p", parsed.name]
    return (["python"] if mode == "docker" else [sys.executable]) + tail


def _windows_job(process):
    """Best-effort child-lifetime management, not a security boundary."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    class Limits(ctypes.Structure):
        _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                    ("flags", wintypes.DWORD), ("minimum", ctypes.c_size_t), ("maximum", ctypes.c_size_t),
                    ("active", wintypes.DWORD), ("affinity", ctypes.c_size_t),
                    ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]
    class Extended(ctypes.Structure):
        _fields_ = [("basic", Limits), ("io", ctypes.c_uint64 * 6),
                    ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                    ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateJobObjectW(None, None)
    if not handle:
        return None
    info = Extended()
    info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)) or not kernel.AssignProcessToJobObject(handle, int(process._handle)):
        kernel.CloseHandle(handle)
        return None
    return lambda: kernel.CloseHandle(handle)


def bounded_run(argv, cwd, cancel, timeout=30):
    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "TEMP", "TMP", "PATH") if key in os.environ}
    env.update({"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, creationflags=flags, start_new_session=os.name != "nt")
    close_job = _windows_job(process)
    output = bytearray()
    overflow = threading.Event()
    def drain():
        while True:
            chunk = process.stdout.read(1024)
            if not chunk:
                return
            output.extend(chunk)
            if len(output) > 64000:
                del output[:-64000]
                overflow.set()
    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    started = time.monotonic()
    status = "FINISHED"
    while process.poll() is None:
        if cancel.is_set() or overflow.is_set() or time.monotonic() - started > timeout:
            status = "CANCELLED" if cancel.is_set() else "OUTPUT_LIMIT" if overflow.is_set() else "TIMEOUT"
            if os.name == "nt":
                if close_job:
                    close_job()
                    close_job = None
                else:
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=5,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
                if process.poll() is None:
                    process.kill()
            else:
                import signal
                os.killpg(process.pid, signal.SIGKILL)
            break
        cancel.wait(0.05)
    process.wait(timeout=5)
    if close_job:
        close_job()
    reader.join(timeout=2)
    process.stdout.close()
    return {"execution_status": status, "exit_code": process.returncode,
            "output": output.decode("utf-8", errors="replace"), "seconds": round(time.monotonic() - started, 3)}


def execute(root, ref, tests, mode, cancel):
    if mode not in {"native", "docker"}:
        raise ValueError("未知执行环境")
    if mode == "docker" and not capabilities()["docker"]["available"]:
        raise ValueError("隔离环境不可用，不能执行或判为通过")
    results = []
    with tempfile.TemporaryDirectory(prefix="intentflow-v2-run-") as temp:
        work = Path(temp) / "snapshot"
        work.mkdir()
        code_commit = snapshot(root, ref, work)
        for test in tests:
            if cancel.is_set():
                break
            path = work / relative_path(test["content"]["path"], python=True)
            if not path.is_file():
                results.append({"test_id": test["id"], "verdict": "UNKNOWN", "reason": "登记测试不在当前代码快照中"})
                continue
            argv = _command(test, mode)
            container_name = ""
            if mode == "docker":
                from uuid import uuid4
                container_name = "intentflow-run-" + uuid4().hex
                argv = [shutil.which("docker"), "run", "--pull", "never", "--name", container_name, "--rm", "--network", "none", "--read-only",
                        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "64",
                        "--memory", "256m", "--cpus", "1", "--user", "65534:65534",
                        "--tmpfs", "/tmp:rw,nosuid,size=32m", "-v", str(work) + ":/workspace:ro",
                        "-w", "/workspace", os.environ["INTENTFLOW_EXECUTION_IMAGE"], *argv]
            try:
                result = bounded_run(argv, work, cancel)
            finally:
                if container_name:
                    # Killing the Docker client alone does not stop its container.
                    subprocess.run([shutil.which("docker"), "rm", "-f", container_name],
                                   capture_output=True, timeout=10)
            # An empty unittest suite exits successfully: it is not evidence.
            no_tests = "Ran 0 tests" in result["output"] or "no tests ran" in result["output"].lower()
            environment_error = "ModuleNotFoundError" in result["output"] or "ImportError" in result["output"]
            verdict = "UNKNOWN" if result["execution_status"] != "FINISHED" or no_tests or environment_error else (
                "PASS" if result["exit_code"] == 0 else "FAIL")
            results.append({"test_id": test["id"], "revision_id": test["revision_id"],
                            "rule_ids": test["content"]["rule_ids"], "verdict": verdict, **result})
    return {"code_commit": code_commit, "results": results, "environment": environment(mode),
            "execution_mode": mode, "isolated": mode == "docker"}
