"""Git commit snapshots; no live checkout mutations during verification."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from intentflow_core.rules import matches

def git(root, *args):
    proc = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=root,
                          capture_output=True, encoding="utf-8", errors="replace", timeout=30)
    if proc.returncode:
        raise ValueError(proc.stderr.strip() or "Git command failed")
    return proc.stdout

def repository(path):
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Repository directory does not exist")
    actual = Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve()
    if actual != root:
        raise ValueError("Choose the Git repository root")
    return root

def commit(root, ref):
    if not ref or ref.startswith("-"):
        raise ValueError("Invalid commit reference")
    return git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()

def context(root):
    root = repository(root)
    names = git(root, "ls-files").splitlines()
    readme = next((p for p in names if p.lower() == "readme.md"), "")
    return {"files": names[:300], "readme": (root / readme).read_text(encoding="utf-8", errors="replace")[:20000] if readme else "",
            "history": git(root, "log", "-8", "--oneline"), "head": commit(root, "HEAD")}

def verify(root, baseline, final, contract):
    root = repository(root)
    baseline, final = commit(root, baseline), commit(root, final)
    git(root, "merge-base", "--is-ancestor", baseline, final)
    # no-renames returns deleted old names AND added new names, so renames cannot bypass scope.
    files = sorted(set(git(root, "diff", "--no-renames", "--name-only", "-z", baseline, final, "--").strip("\0").split("\0")) - {""})
    protected = [p for p in files if any(matches(p, g) for g in contract["protected_scope"])]
    outside = [p for p in files if not any(matches(p, g) for g in contract["allowed_scope"])]
    report = {"baseline_commit": baseline, "final_commit": final, "changed_files": files,
              "diff": git(root, "diff", "--no-ext-diff", "--no-textconv", baseline, final, "--")[:100000],
              "L1": {"status": "REJECT" if protected or outside else "PASS",
                     "protected_violations": protected, "outside_allowed": outside},
              "L2": [], "L3": [], "L4": "AWAITING_RUNTIME_EVIDENCE"}
    with tempfile.TemporaryDirectory(prefix="intentflow-verify-") as tmp:
        # Clone local immutable commit, ignoring uncommitted working-tree files.
        git(tmp, "clone", "--quiet", "--no-hardlinks", "--", str(root), str(Path(tmp) / "snapshot"))
        snapshot = Path(tmp) / "snapshot"
        git(snapshot, "checkout", "--quiet", "--detach", final)
        commands = [("L2", c) for c in contract["preservation_tests"]]
        commands += [("L3", c) for c in contract["acceptance_tests"]]
        for level, command in commands:
            argv = [sys.executable if value == "{python}" else value for value in command]
            try:
                proc = subprocess.run(argv, cwd=snapshot, shell=False, capture_output=True,
                                      encoding="utf-8", errors="replace", timeout=60,
                                      env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
                result = {"command": command, "exit_code": proc.returncode,
                          "output": (proc.stdout + proc.stderr)[-16000:]}
            except (OSError, subprocess.TimeoutExpired) as exc:
                result = {"command": command, "exit_code": -1, "output": str(exc)}
            report[level].append(result)
    passed = not protected and not outside and all(r["exit_code"] == 0 for layer in ("L2", "L3") for r in report[layer])
    report["status"] = "PASS" if passed else "REJECT"
    report["findings"] = (
        (["PROTECTED_SCOPE_VIOLATION"] if protected else [])
        + (["ALLOWED_SCOPE_VIOLATION"] if outside else [])
        + (["PRESERVATION_TEST_FAILURE"] if any(r["exit_code"] for r in report["L2"]) else [])
        + (["ACCEPTANCE_TEST_FAILURE"] if any(r["exit_code"] for r in report["L3"]) else [])
    )
    return report
