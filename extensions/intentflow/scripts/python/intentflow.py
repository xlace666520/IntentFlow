#!/usr/bin/env python3
"""Deterministic artifact and verification engine for IntentFlow V0.1."""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml


VALID_ID = re.compile(r"^[A-Z]{2}-[0-9]{3,}$")


def _root(value: str) -> Path:
    root = Path(value).resolve()
    if not root.is_dir():
        raise SystemExit(f"Project root does not exist: {root}")
    return root


def _safe_id(value: str, prefix: str) -> str:
    value = value.upper()
    if not VALID_ID.fullmatch(value) or not value.startswith(prefix + "-"):
        raise SystemExit(f"Invalid {prefix} id: {value}")
    return value


def _project_path(root: Path, value: str | Path) -> Path:
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise SystemExit(f"Path must be project-relative: {value}")
    candidate = root / relative
    cursor = root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise SystemExit(f"Refusing symlinked project path: {value}")
    try:
        candidate.resolve(strict=False).relative_to(root)
    except (OSError, ValueError):
        raise SystemExit(f"Path escapes project root: {value}") from None
    return candidate


def _write_new(root: Path, path: Path, content: str, force: bool) -> None:
    _project_path(root, path.relative_to(root))
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing artifact: {path}")
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
    print(path)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise SystemExit(f"Required artifact not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"Expected a YAML mapping: {path}")
    return data


def field(args: argparse.Namespace) -> int:
    root = _root(args.root)
    case_id = _safe_id(args.id, "FE")
    evidence = args.evidence or ["[NEEDS EVIDENCE]"]
    body = f"""# Field Case: {case_id}

- **ID**: {case_id}
- **Created**: {date.today().isoformat()}

## Context

{args.context}

## Stakeholders

{args.stakeholders}

## Observed Problem

{args.problem}

## Evidence

""" + "\n".join(f"- {item}" for item in evidence) + f"""

## Current Behavior

{args.current_behavior}

## Expected Situation

{args.expected_situation}

## Impact

{args.impact}

## Open Questions

{args.open_questions}
"""
    _write_new(root, root / ".intentflow" / "field-cases" / case_id / "field-case.md", body, args.force)
    return 0


def propose(args: argparse.Namespace) -> int:
    root = _root(args.root)
    proposal_id = _safe_id(args.id, "CP")
    case_id = _safe_id(args.field_case, "FE")
    case_path = root / ".intentflow" / "field-cases" / case_id / "field-case.md"
    if not case_path.is_file():
        raise SystemExit(f"Source Field Case not found: {case_path}")
    decision = args.decision.upper()
    if decision not in {"GO", "OBSERVE", "REJECT"}:
        raise SystemExit("Decision must be GO, OBSERVE, or REJECT")
    body = f"""# Change Proposal: {proposal_id}

- **Proposal ID**: {proposal_id}
- **Source Field Case**: [{case_id}](../field-cases/{case_id}/field-case.md)
- **Decision**: {decision}

## Problem Statement

{args.problem}

## Why Change

{args.why_change}

## Expected Outcome

{args.expected_outcome}

## In Scope

{args.in_scope}

## Out of Scope

{args.out_of_scope}

## Field Success Metric

{args.field_success_metric}

## Specification Handoff

Only a `GO` proposal may be handed to `/speckit.specify`.

- Problem: {args.problem}
- Expected outcome: {args.expected_outcome}
- Scope: {args.in_scope}
- Constraints: {args.constraints}
- Field success metric: {args.field_success_metric}
"""
    _write_new(root, root / ".intentflow" / "change-proposals" / proposal_id / "change-proposal.md", body, args.force)
    return 0


def intent(args: argparse.Namespace) -> int:
    root = _root(args.root)
    intent_id = _safe_id(args.id, "EI")
    case_id = _safe_id(args.field_case, "FE")
    proposal_id = _safe_id(args.change_proposal, "CP")
    source_paths = {
        "field_case": root / ".intentflow" / "field-cases" / case_id / "field-case.md",
        "change_proposal": root / ".intentflow" / "change-proposals" / proposal_id / "change-proposal.md",
        "spec": _project_path(root, args.spec),
    }
    for path in source_paths.values():
        if not path.is_file():
            raise SystemExit(f"Required source not found: {path}")
    data = {
        "intent_id": intent_id,
        "source": {
            "field_case": case_id,
            "change_proposal": proposal_id,
            "spec": args.spec.replace("\\", "/"),
        },
        "goal": args.goal,
        "change_boundary": args.change_boundary,
        "allowed_scope": args.allowed_scope,
        "protected_scope": args.protected_scope,
        "protected_behavior": args.protected_behavior,
        "invariants": args.invariant,
        "acceptance": {
            "criteria": args.acceptance,
            "test_command": args.test_command,
        },
        "field_target": args.field_target,
    }
    path = _project_path(root, Path(args.spec).parent / "intent.yaml")
    _write_new(root, path, yaml.safe_dump(data, sort_keys=False, allow_unicode=True), args.force)
    return 0


def _matches(path: str, pattern: str) -> bool:
    try:
        from intentflow_core.rules import matches
        return matches(path, pattern)
    except ImportError:
        pass  # Standalone V0.1 extension installation keeps its compatibility fallback.
    path = path.replace("\\", "/").lstrip("./")
    pattern = pattern.replace("\\", "/").lstrip("./")
    if pattern.endswith("/**"):
        return path == pattern[:-3] or path.startswith(pattern[:-2])
    return fnmatch.fnmatchcase(path, pattern)


def _changed_files(root: Path, baseline: str) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--name-only", baseline, "--"],
        cwd=root,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if proc.returncode:
        raise SystemExit(f"git diff failed: {proc.stderr.strip()}")
    return sorted({line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()})


def _run_tests(root: Path, command: list[str]) -> tuple[int, str]:
    if not command:
        return 2, "No acceptance test command declared"
    command = list(command)
    if command[0] == "{python}":
        command[0] = sys.executable
    proc = subprocess.run(
        command,
        cwd=root,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode, output[-6000:]


def verify(args: argparse.Namespace) -> int:
    root = _root(args.root)
    intent_path = _project_path(root, args.intent)
    data = _read_yaml(intent_path)
    changed = _changed_files(root, args.baseline)
    protected = [str(item) for item in data.get("protected_scope", [])]
    allowed = [str(item) for item in data.get("allowed_scope", [])]
    violations = [path for path in changed if any(_matches(path, pattern) for pattern in protected)]
    outside = [
        path for path in changed
        if allowed and not any(_matches(path, pattern) for pattern in allowed)
        and not path.startswith((".intentflow/", "specs/"))
    ]
    acceptance = data.get("acceptance", {})
    command = acceptance.get("test_command", []) if isinstance(acceptance, dict) else []
    if not isinstance(command, list) or not all(isinstance(item, str) for item in command):
        command = []
    test_code, test_output = _run_tests(root, command)
    source = data.get("source", {})
    trace_paths = []
    if isinstance(source, dict):
        case = source.get("field_case")
        proposal = source.get("change_proposal")
        spec = source.get("spec")
        if case:
            trace_paths.append(root / ".intentflow" / "field-cases" / str(case) / "field-case.md")
        if proposal:
            trace_paths.append(root / ".intentflow" / "change-proposals" / str(proposal) / "change-proposal.md")
        if spec:
            trace_paths.append(root / str(spec))
    missing_trace = [str(path.relative_to(root)).replace("\\", "/") for path in trace_paths if not path.is_file()]
    task_candidates = list(root.glob("specs/*/tasks.md"))
    if not task_candidates:
        missing_trace.append("specs/<feature>/tasks.md")

    reasons = []
    if violations:
        reasons.append("PROTECTED_SCOPE_VIOLATION")
    if test_code != 0:
        reasons.append("ACCEPTANCE_TEST_FAILURE")
    if missing_trace:
        reasons.append("TRACEABILITY_GAP")
    status = "REJECT" if violations or test_code != 0 else ("PASS_WITH_WARNING" if outside or missing_trace else "PASS")
    intent_id = str(data.get("intent_id", "EI-UNKNOWN"))
    report = f"""# Intent Verification Report: {intent_id}

- **Status**: {status}
- **Baseline**: `{args.baseline}`
- **Intent**: `{args.intent}`

## Scope

- Changed files: {len(changed)}
- Allowed-scope exceptions: {len(outside)}
- Protected-scope violations: {len(violations)}

### Changed Files

""" + "\n".join(f"- `{path}`" for path in changed) + "\n\n### Findings\n\n" + (
        "\n".join(f"- **{reason}**" for reason in reasons) if reasons else "- No blocking findings"
    ) + "\n" + "\n".join(f"  - `{path}`" for path in violations) + f"""

## Protected Behavior and Invariants

- Test return code: {test_code}
- Protected behaviors declared: {len(data.get('protected_behavior', []))}
- Invariants declared: {len(data.get('invariants', []))}

## Acceptance Evidence

```text
{test_output or '[no output]'}
```

## Traceability

- Missing artifacts: {', '.join(missing_trace) if missing_trace else 'None'}
- Task artifact present: {'yes' if task_candidates else 'no'}

## Verdict

{status}
"""
    output = root / ".intentflow" / "verifications" / f"{intent_id}.md"
    _write_new(root, output, report, args.force)
    print(status)
    for reason in reasons:
        print(reason)
    return 0 if status in {"PASS", "PASS_WITH_WARNING"} else 1


def _target_passed(targets: list[Any], evidence: dict[str, Any]) -> tuple[bool, list[str]]:
    try:
        from intentflow_core.rules import target_passed
        return target_passed(targets, evidence)
    except ImportError:
        pass  # No Core dependency required for standalone Spec Kit installs.
    failures = []
    for target in map(str, targets):
        match = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*==\s*(-?\d+(?:\.\d+)?)\s*", target)
        if not match:
            failures.append(f"unsupported target expression: {target}")
            continue
        key, expected_text = match.groups()
        expected = float(expected_text)
        actual = evidence.get(key)
        if not isinstance(actual, (int, float)) or float(actual) != expected:
            failures.append(f"{key}: expected {expected_text}, got {actual!r}")
    return not failures, failures


def outcome(args: argparse.Namespace) -> int:
    root = _root(args.root)
    intent_data = _read_yaml(_project_path(root, args.intent))
    evidence = _read_yaml(_project_path(root, args.runtime_evidence))
    verification = _project_path(root, args.verification)
    if not verification.is_file():
        raise SystemExit(f"Verification report not found: {verification}")
    verification_text = verification.read_text(encoding="utf-8")
    implementation = "PASS" if "**Status**: PASS" in verification_text else "REJECT"
    passed, failures = _target_passed(intent_data.get("field_target", []), evidence)
    field_outcome = "PASS" if passed else "PARTIAL"
    new_issue = str(evidence.get("new_issue", "")).strip()
    decision = "ADJUST" if new_issue else ("CLOSE" if implementation == "PASS" and passed else "OBSERVE")
    intent_id = str(intent_data.get("intent_id", "EI-UNKNOWN"))
    body = f"""# Outcome Review: {intent_id}

## Implementation Result

{implementation}

## Original Field Outcome

{field_outcome}

## Runtime Evidence

`{args.runtime_evidence}`

## Effect Gap

{'; '.join(failures) if failures else 'No gap detected for the original field target.'}

## New Field Issue

{'Detected: ' + new_issue if new_issue else 'None detected'}

## Decision

{decision}
"""
    _write_new(root, root / ".intentflow" / "outcomes" / f"{intent_id}.md", body, args.force)
    if new_issue:
        proposal_id = _safe_id(args.next_proposal_id, "CP")
        source = intent_data.get("source", {})
        case_id = source.get("field_case", "FE-UNKNOWN") if isinstance(source, dict) else "FE-UNKNOWN"
        proposal = f"""# Change Proposal: {proposal_id}

- **Proposal ID**: {proposal_id}
- **Source Field Case**: {case_id}
- **Decision**: GO
- **Predecessor Intent**: {intent_id}

## Problem Statement

{new_issue}

## Why Change

The original field target was achieved, but runtime evidence exposed a new user-facing effect gap.

## Expected Outcome

Users receive actionable feedback for the newly observed condition.

## In Scope

User feedback behavior related to the detected issue.

## Out of Scope

Unrelated system behavior.

## Field Success Metric

To be clarified in the next `/speckit.specify` cycle.
"""
        _write_new(root, root / ".intentflow" / "change-proposals" / proposal_id / "change-proposal.md", proposal, args.force)
    print(f"Implementation Result: {implementation}")
    print(f"Original Field Outcome: {field_outcome}")
    print(f"New Field Issue: {'Detected' if new_issue else 'None'}")
    print(decision)
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="IntentFlow deterministic workflow engine")
    p.add_argument("--root", default=".", help="project root")
    sub = p.add_subparsers(dest="command", required=True)

    f = sub.add_parser("field")
    f.add_argument("--id", required=True); f.add_argument("--context", required=True)
    f.add_argument("--stakeholders", required=True); f.add_argument("--problem", required=True)
    f.add_argument("--evidence", action="append"); f.add_argument("--current-behavior", required=True)
    f.add_argument("--expected-situation", required=True); f.add_argument("--impact", required=True)
    f.add_argument("--open-questions", default="None"); f.add_argument("--force", action="store_true")
    f.set_defaults(func=field)

    pr = sub.add_parser("propose")
    pr.add_argument("--id", required=True); pr.add_argument("--field-case", required=True)
    pr.add_argument("--problem", required=True); pr.add_argument("--why-change", required=True)
    pr.add_argument("--expected-outcome", required=True); pr.add_argument("--in-scope", required=True)
    pr.add_argument("--out-of-scope", required=True); pr.add_argument("--field-success-metric", required=True)
    pr.add_argument("--constraints", default="None"); pr.add_argument("--decision", required=True)
    pr.add_argument("--force", action="store_true"); pr.set_defaults(func=propose)

    it = sub.add_parser("intent")
    it.add_argument("--id", required=True); it.add_argument("--field-case", required=True)
    it.add_argument("--change-proposal", required=True); it.add_argument("--spec", required=True)
    it.add_argument("--goal", required=True); it.add_argument("--change-boundary", required=True)
    it.add_argument("--allowed-scope", action="append", required=True)
    it.add_argument("--protected-scope", action="append", default=[])
    it.add_argument("--protected-behavior", action="append", default=[])
    it.add_argument("--invariant", action="append", required=True)
    it.add_argument("--acceptance", action="append", required=True)
    it.add_argument("--test-command", action="append", required=True)
    it.add_argument("--field-target", action="append", required=True)
    it.add_argument("--force", action="store_true"); it.set_defaults(func=intent)

    ve = sub.add_parser("verify")
    ve.add_argument("--intent", required=True); ve.add_argument("--baseline", default="HEAD")
    ve.add_argument("--force", action="store_true"); ve.set_defaults(func=verify)

    oc = sub.add_parser("outcome")
    oc.add_argument("--intent", required=True); oc.add_argument("--verification", required=True)
    oc.add_argument("--runtime-evidence", required=True); oc.add_argument("--next-proposal-id", default="CP-002")
    oc.add_argument("--force", action="store_true"); oc.set_defaults(func=outcome)
    return p


def main() -> int:
    args = parser().parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
