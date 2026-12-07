"""Stage presentation follows the active contract without changing its identity."""
from types import SimpleNamespace

import pytest

from intentflow_core.case_contracts import definition, for_project, guide
from intentflow_core.decision_contracts import compile_contract
from tests.v20.test_decision_apply_recovery import apply
from tests.v20.test_decision_options import decision_case, preview


@pytest.mark.parametrize("number, option", [(1, None), (2, None), (3, None), (4, None),
    (3, "A"), (3, "B"), (3, "C"), (4, "A"), (4, "B"), (4, "C")])
def test_early_stages_use_business_language(number, option):
    original = compile_contract(option, number) if option else definition(number)
    project = SimpleNamespace(details={"teaching_round": number,
        "decision_contracts": {str(number): original} if option else {}})
    contract = for_project(project)
    assert contract["task"] == original["task"]
    assert contract.get("contract_hash") == original.get("contract_hash")
    for stage in ("project-context", "problem-evidence", "specification", "next-change"):
        lesson = guide(number, stage, [], contract)
        shown = lesson["display_task"] + lesson["notebook"]["self_checks"][0]["help"]
        for identifier in ("create_ticket", "assign_ticket", "finish_ticket", "assignee_name",
                           "set_contact", "resident_detail", "round1_tasks.py", "readmodel.py"):
            assert identifier not in shown
    for stage in ("engineering-intent", "software-change"):
        assert ".py" in guide(number, stage, [], contract)["display_task"]
    assert contract["business_task"] and len(contract["stage_tasks"]) == 8


def test_switching_decision_option_immediately_updates_guide_task(decision_case):
    client, project, _, _ = decision_case
    pid = project["id"]
    path = f"/api/projects/{pid}/learning/guide/specification"
    previous = client.get(path).json()
    for option, phrase, focus in (("B", "改约记录", "改约"), ("C", "逾期人工复核", "逾期")):
        candidate = preview(client, pid, option).json()
        assert phrase in candidate["display_task"]
        assert "set_contact" not in candidate["display_task"]
        apply(client, pid, candidate, key=f"apply-{option}")
        current = client.get(path).json()
        assert current["contract_hash"] == candidate["contract"]["contract_hash"]
        assert current["contract_hash"] != previous.get("contract_hash")
        assert phrase in current["display_task"]
        assert focus in current["focus"]
        previous = current
