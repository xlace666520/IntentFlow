"""Tests for the IntentFlow extension, preset, Trae output, and engine."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import yaml
from typer.testing import CliRunner

from specify_cli import app
from specify_cli.extensions import ExtensionManager, ExtensionManifest
from specify_cli.presets import PresetManager, PresetManifest, PresetResolver


ROOT = Path(__file__).resolve().parents[3]
EXTENSION = ROOT / "extensions" / "intentflow"
PRESET = ROOT / "presets" / "intentflow"
ENGINE = EXTENSION / "scripts" / "python" / "intentflow.py"
COMMANDS = {
    "speckit.intentflow.field",
    "speckit.intentflow.propose",
    "speckit.intentflow.intent",
    "speckit.intentflow.verify",
    "speckit.intentflow.outcome",
}


def run_engine(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ENGINE), "--root", str(project), *args],
        cwd=project,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


def init_git(project: Path) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "IntentFlow Test", "GIT_AUTHOR_EMAIL": "test@example.com",
           "GIT_COMMITTER_NAME": "IntentFlow Test", "GIT_COMMITTER_EMAIL": "test@example.com"}
    subprocess.run(["git", "init", "-q"], cwd=project, check=True, env=env)
    subprocess.run(["git", "add", "."], cwd=project, check=True, env=env)
    subprocess.run(["git", "commit", "-qm", "baseline"], cwd=project, check=True, env=env)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, check=True, text=True,
                          encoding="utf-8", capture_output=True, env=env).stdout.strip()


def create_artifacts(project: Path, *, protected: list[str] | None = None) -> Path:
    case = project / ".intentflow" / "field-cases" / "FE-001"
    proposal = project / ".intentflow" / "change-proposals" / "CP-001"
    feature = project / "specs" / "001-capacity"
    case.mkdir(parents=True); proposal.mkdir(parents=True); feature.mkdir(parents=True)
    (case / "field-case.md").write_text("# FE-001\n", encoding="utf-8")
    (proposal / "change-proposal.md").write_text("# CP-001\n", encoding="utf-8")
    (feature / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (feature / "plan.md").write_text("# Plan\n", encoding="utf-8")
    (feature / "tasks.md").write_text("# Tasks\n", encoding="utf-8")
    data = {
        "intent_id": "EI-001",
        "source": {"field_case": "FE-001", "change_proposal": "CP-001", "spec": "specs/001-capacity/spec.md"},
        "goal": "prevent overbooking", "change_boundary": "enrollment only",
        "allowed_scope": ["backend/enrollment/**"], "protected_scope": protected or ["backend/auth/**"],
        "protected_behavior": ["login behavior", "cancel behavior"],
        "invariants": ["registration_count <= capacity", "one_student_one_registration"],
        "acceptance": {"criteria": ["tests pass"], "test_command": [sys.executable, "-c", "print('tests pass')"]},
        "field_target": ["overbooking_rate == 0"],
    }
    intent = feature / "intent.yaml"
    intent.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return intent


class TestManifests:
    def test_extension_manifest_and_commands(self):
        manifest = ExtensionManifest(EXTENSION / "extension.yml")
        assert manifest.id == "intentflow"
        assert {item["name"] for item in manifest.commands} == COMMANDS
        assert (EXTENSION / manifest.scripts[0]["file"]).is_file()

    def test_preset_manifest_and_composition(self):
        manifest = PresetManifest(PRESET / "preset.yml")
        assert manifest.id == "intentflow"
        assert {item["strategy"] for item in manifest.templates} == {"append"}
        assert {item["name"] for item in manifest.templates} == {"spec-template", "plan-template", "tasks-template"}


class TestInstallAndTrae:
    def test_extension_installs(self, tmp_path: Path):
        (tmp_path / ".specify").mkdir()
        manifest = ExtensionManager(tmp_path).install_from_directory(EXTENSION, "1.0.5", register_commands=False)
        assert manifest.id == "intentflow"
        assert (tmp_path / ".specify/extensions/intentflow/scripts/python/intentflow.py").is_file()

    def test_trae_init_then_extension_and_preset_install(self, tmp_path: Path):
        with patch.object(Path, "cwd", return_value=tmp_path):
            result = CliRunner().invoke(app, ["init", "--here", "--force", "--non-interactive",
                                              "--integration", "trae", "--ignore-agent-tools", "--script", "py"])
        assert result.exit_code == 0, result.output
        ExtensionManager(tmp_path).install_from_directory(EXTENSION, "1.0.5")
        PresetManager(tmp_path).install_from_directory(PRESET, "1.0.5")
        for command in COMMANDS:
            skill = command.replace(".", "-")
            assert (tmp_path / ".trae" / "skills" / skill / "SKILL.md").is_file()
        resolved = PresetResolver(tmp_path).resolve_content("spec-template")
        assert resolved and "IntentFlow Traceability" in resolved
        assert "Feature Specification" in resolved


class TestArtifacts:
    def test_field_proposal_and_intent_creation(self, tmp_path: Path):
        result = run_engine(tmp_path, "field", "--id", "FE-001", "--context", "campus",
                            "--stakeholders", "students", "--problem", "overbooking",
                            "--evidence", "capacity=30 actual=34", "--current-behavior", "34 accepted",
                            "--expected-situation", "at most 30", "--impact", "capacity breach")
        assert result.returncode == 0, result.stderr
        result = run_engine(tmp_path, "propose", "--id", "CP-001", "--field-case", "FE-001",
                            "--problem", "overbooking", "--why-change", "capacity invariant",
                            "--expected-outcome", "zero overbooking", "--in-scope", "enrollment",
                            "--out-of-scope", "auth", "--field-success-metric", "overbooking_rate == 0",
                            "--decision", "GO")
        assert result.returncode == 0, result.stderr
        feature = tmp_path / "specs/001-capacity"; feature.mkdir(parents=True)
        (feature / "spec.md").write_text("# Spec\n", encoding="utf-8")
        result = run_engine(tmp_path, "intent", "--id", "EI-001", "--field-case", "FE-001",
                            "--change-proposal", "CP-001", "--spec", "specs/001-capacity/spec.md",
                            "--goal", "prevent overbooking", "--change-boundary", "enrollment only",
                            "--allowed-scope", "backend/enrollment/**", "--protected-scope", "backend/auth/**",
                            "--protected-behavior", "login", "--invariant", "count <= capacity",
                            "--acceptance", "tests pass", "--test-command", sys.executable,
                            "--test-command=-c", "--test-command", "print('ok')",
                            "--field-target", "overbooking_rate == 0")
        assert result.returncode == 0, result.stderr
        intent = yaml.safe_load((feature / "intent.yaml").read_text(encoding="utf-8"))
        assert intent["source"]["field_case"] == "FE-001"
        assert intent["protected_scope"] == ["backend/auth/**"]


class TestVerificationAndOutcome:
    def test_pass_verification(self, tmp_path: Path):
        intent = create_artifacts(tmp_path)
        enrollment = tmp_path / "backend/enrollment"; enrollment.mkdir(parents=True)
        (enrollment / "service.py").write_text("before = True\n", encoding="utf-8")
        baseline = init_git(tmp_path)
        (enrollment / "service.py").write_text("fixed = True\n", encoding="utf-8")
        result = run_engine(tmp_path, "verify", "--intent", str(intent.relative_to(tmp_path)),
                            "--baseline", baseline)
        assert result.returncode == 0, result.stderr
        assert "PASS" in result.stdout
        assert "**Status**: PASS" in (tmp_path / ".intentflow/verifications/EI-001.md").read_text(encoding="utf-8")

    def test_protected_scope_rejects(self, tmp_path: Path):
        intent = create_artifacts(tmp_path)
        auth = tmp_path / "backend/auth"; auth.mkdir(parents=True)
        (auth / "token.py").write_text("before = True\n", encoding="utf-8")
        baseline = init_git(tmp_path)
        (auth / "token.py").write_text("changed = True\n", encoding="utf-8")
        result = run_engine(tmp_path, "verify", "--intent", str(intent.relative_to(tmp_path)),
                            "--baseline", baseline)
        assert result.returncode == 1
        assert "PROTECTED_SCOPE_VIOLATION" in result.stdout
        report = (tmp_path / ".intentflow/verifications/EI-001.md").read_text(encoding="utf-8")
        assert "**Status**: REJECT" in report
        assert "backend/auth/token.py" in report

    def test_outcome_creates_next_proposal(self, tmp_path: Path):
        intent = create_artifacts(tmp_path)
        verification = tmp_path / ".intentflow/verifications/EI-001.md"
        verification.parent.mkdir(parents=True)
        verification.write_text("- **Status**: PASS\n", encoding="utf-8")
        evidence = tmp_path / ".intentflow/runtime-evidence/RE-001.yaml"
        evidence.parent.mkdir(parents=True)
        evidence.write_text("overbooking_rate: 0\nnew_issue: users cannot tell the activity is full\n", encoding="utf-8")
        result = run_engine(tmp_path, "outcome", "--intent", str(intent.relative_to(tmp_path)),
                            "--verification", str(verification.relative_to(tmp_path)),
                            "--runtime-evidence", str(evidence.relative_to(tmp_path)),
                            "--next-proposal-id", "CP-002")
        assert result.returncode == 0, result.stderr
        assert "Original Field Outcome: PASS" in result.stdout
        assert "New Field Issue: Detected" in result.stdout
        assert (tmp_path / ".intentflow/change-proposals/CP-002/change-proposal.md").is_file()

