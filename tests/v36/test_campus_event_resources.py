import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from intentflow_core.cases.campus_adapter import CampusCaseAdapter


ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / "examples/campus-enrollment"
EVENTS = CASE / "events"
RUNNER = ROOT / "intentflow_core/cases/campus_event_runner.py"
REFERENCE = ROOT / "intentflow_core/cases/campus_reference"
EVENT_IDS = [
    "EVT-CAMPUS-M-CHG-01",
    "EVT-CAMPUS-M-ERR-02",
    "EVT-CAMPUS-Q-CHG-01",
    "EVT-CAMPUS-Q-ERR-02",
]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_campus_event_catalog_and_evidence_are_case_scoped_and_hash_checked():
    document = read_json(EVENTS / "event_definitions.json")
    assert document["case_id"] == "campus-enrollment"
    assert document["case_version"] == "campus-contract-1.0"
    assert [event["event_id"] for event in document["events"]] == EVENT_IDS

    manifest = read_json(EVENTS / "manifest.json")
    contracts = read_json(EVENTS / "maintenance_contracts_r4.json")["contracts"]
    covered = {"event_definitions.json", "maintenance_contracts_r4.json"}
    for event in document["events"]:
        for material in event["visible_evidence_files"]:
            assert material["material_id"].startswith("campus-event-")
            covered.add(material["file"])
        revision = event["maintenance_contract_id"]
        if event["kind"] == "business_change":
            assert contracts[revision]["option_id"] == event["option_id"]
            assert event["requires_contract_revision"]
        else:
            assert revision is None
            assert not event["requires_contract_revision"]
    assert set(manifest) == covered
    for name, digest in manifest.items():
        text = (EVENTS / name).read_text(encoding="utf-8")
        assert hashlib.sha256(text.encode("utf-8")).hexdigest() == digest


def case_reference(path, option, revised):
    branch = REFERENCE / f"option-{option}"
    path.mkdir()
    shutil.copyfile(CASE / "models.py", path / "models.py")
    for layer in (
        REFERENCE / "round-01",
        REFERENCE / "round-02",
        branch / "round-03",
        branch / "round-04",
        *((branch / "maintenance",) if revised else ()),
    ):
        for source in layer.glob("*.py"):
            shutil.copyfile(source, path / source.name)


def replay(event, case, revision):
    inputs = {
        key: event[key] for key in ("fixture_id", "required_checks", "logical_time", "seed")
    }
    inputs["maintenance_revision"] = revision
    output = subprocess.run(
        [sys.executable, "-B", str(RUNNER), str(case), json.dumps(inputs)],
        cwd=case,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=15,
    )
    return json.loads(output.stdout)


@pytest.mark.parametrize("event_id", EVENT_IDS)
def test_reference_replay_is_deterministic_and_enforces_published_event(event_id, tmp_path):
    document = read_json(EVENTS / "event_definitions.json")
    event = next(item for item in document["events"] if item["event_id"] == event_id)
    revision = event["maintenance_contract_id"]
    for location in ("first", "second"):
        case_reference(tmp_path / location, event["option_id"], revised=bool(revision))

    first = replay(event, tmp_path / "first", revision)
    assert first == replay(event, tmp_path / "second", revision)
    assert first["checks"] == dict.fromkeys(event["required_checks"], True)
    assert set(first) == {"state", "checks", "restore_result", "corrupt_file_preserved"}
    assert first["state"]["activities"]
    if revision:
        case_reference(tmp_path / "before", event["option_id"], revised=False)
        historical = replay(event, tmp_path / "before", None)
        assert historical["checks"] == dict.fromkeys(event["required_checks"], True)
        revised_against_old_code = replay(event, tmp_path / "before", revision)
        assert not all(revised_against_old_code["checks"].values())
    else:
        case_reference(tmp_path / "after", event["option_id"], revised=True)
        revised = replay(event, tmp_path / "after", f"maint-CAMPUS-{event['option_id']}-r4-v2")
        assert revised["checks"] == dict.fromkeys(event["required_checks"], True)


@pytest.mark.parametrize("option", ["M", "Q"])
def test_released_maintenance_test_is_discovered_and_executed(option, tmp_path):
    case = tmp_path / "case"
    case_reference(case, option, revised=True)
    for name, source in CampusCaseAdapter().maintenance_test_files(ROOT, option).items():
        target = case / name
        target.parent.mkdir()
        target.write_text(source, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_round04_events.py"],
        cwd=case,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert "Ran 1 test" in result.stderr
