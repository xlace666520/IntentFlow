from pathlib import Path
import pytest
from sqlalchemy import select
from tests.v20.test_foundation import client
from intentflow_core.property_behavior import MaintenanceSystem
from intentflow_core.property_case import LEGACY_PROBLEM_STATEMENT, PROPERTY_PROBLEM_STATEMENT, reference_draft, refresh_legacy_reference_drafts
from intentflow_core.models import Project, SkillRun, database


def post(client, url, body):
    response = client.post(url, json=body)
    assert response.status_code < 300, response.text
    return response.json()


def new_case(client):
    return post(client, "/api/projects", {"name": "完整物业案例", "mode": "property"})


def test_problem_reference_uses_actual_expected_gap_statement():
    draft = reference_draft("evidence-analysis", None, None)
    assert draft["problem_statement"] == PROPERTY_PROBLEM_STATEMENT


def test_legacy_pending_reference_is_refreshed_without_overwriting_user_text(tmp_path):
    engine, factory = database("sqlite:///" + (tmp_path / "drafts.sqlite").as_posix())
    with factory.begin() as session:
        project = Project(name="旧物业案例", details={"example_kind": "property-management"})
        session.add(project); session.flush()
        session.add_all([
            SkillRun(project_id=project.id, skill_id="evidence-analysis", version="1", mode="manual",
                     status="DRAFT", sources=[], inputs={}, suggestion={"problem_statement": LEGACY_PROBLEM_STATEMENT}),
            SkillRun(project_id=project.id, skill_id="evidence-analysis", version="1", mode="manual",
                     status="DRAFT", sources=[], inputs={}, suggestion={"problem_statement": "用户自己修改的内容"}),
        ])
    assert refresh_legacy_reference_drafts(factory) == 1
    assert refresh_legacy_reference_drafts(factory) == 0
    with factory() as session:
        values = [run.suggestion["problem_statement"] for run in session.scalars(select(SkillRun)).all()]
    engine.dispose()
    assert values == [PROPERTY_PROBLEM_STATEMENT, "用户自己修改的内容"]


def review(client, pid, step):
    run = post(client, f"/api/projects/{pid}/workflow/{step}/runs", {"mode": "manual"})
    skills = client.get("/api/skills").json()
    skill = next(s for s in skills if s["id"] == run["skill_id"])
    assert run["inputs"]["draft_source"].startswith("案例参考草稿")
    result = post(client, f"/api/projects/{pid}/runs/{run['id']}/review", {
        "decision": "accept", "output": run["suggestion"], "checklist": [True] * len(skill["checklist"])})
    return result


def test_property_complete_real_workflow(client):
    p = new_case(client); pid = p["id"]; base = f"/api/projects/{pid}"
    assert p["details"]["ai"]["enabled"] is False
    assert [item["title"] for item in p["details"]["agile"]["iterations"]] == [
        "最小可用原型", "前向部署与用户访谈", "从数据中获取需求", "运行与维护"]
    assert "12 条模拟工单" in p["details"]["agile"]["iterations"][2]["goal"]
    assert "业务变更" in p["details"]["agile"]["iterations"][3]["goal"]
    materials = client.get(base + "/artifacts").json()
    assert len(materials) == 13
    assert all(a["kind"] == "Evidence" for a in materials)
    assert all("教材" not in a["data"]["content"] for a in materials)
    assert client.post(base + "/property/replay", json={"confirmed": True}).status_code == 400
    initial = post(client, base + "/property/baseline-check", {"confirmed": True})
    assert initial["content"]["exit_code"] == 1
    assert "Ran 14 tests" in initial["content"]["output"]
    assert "failures=2" in initial["content"]["output"]
    for step in ["project-context", "problem-evidence", "specification"]:
        review(client, pid, step)
    state = client.get(base + "/property").json()
    spec = state["specification_id"]
    session = post(client, base + "/property/prototypes", {"specification_id": spec})
    url = base + f"/property/prototypes/{session['id']}/actions"
    response = post(client, url, {"actor": "resident-a", "event": "submit", "title": "厨房漏水", "location": "1 栋 201"})
    tid = response["session"]["content"]["state"]["tickets"][0]["id"]
    assert post(client, url, {"actor": "resident-b", "event": "view", "ticket_id": tid})["accepted"] is False
    for actor,event,extra in [("dispatcher","accept",{}),("dispatcher","assign",{}),("worker-a","set_contact",{"contact_at":630}),
                              ("worker-a","start",{}),("worker-a","complete",{"result":"阀门已更换"}),("resident-a","close",{})]:
        assert post(client,url,{"actor":actor,"event":event,"ticket_id":tid,**extra})["accepted"]
    post(client,base+"/property/decisions",{"specification_id":spec,"option":"display","reason":"先展示可信信息，短信后续评估。"})
    review(client,pid,"engineering-intent")
    artifacts=client.get(base+"/artifacts").json()
    intent=next(a for a in artifacts if a["kind"]=="EngineeringIntent")
    change=post(client,base+"/changes",{"intent_id":intent["id"]})
    diff=client.get(base+"/property/change-preview").json()["diff"]
    assert '"contact_time"' in diff
    fixed=post(client,base+"/property/apply-fix",{"confirmed":True})
    assert fixed["changed"]
    assert not post(client,base+"/property/apply-fix",{"confirmed":True})["changed"]
    verification=post(client,base+f"/changes/{change['id']}/verify",{"final_commit":"HEAD","execute_tests":True})
    assert verification["data"]["status"]=="PASS",verification
    replay=post(client,base+"/property/replay",{"confirmed":True})
    assert replay["data"]["before"]["metrics"]["contact_visible"]==0
    assert replay["data"]["metrics"]=={"contact_visible":6,"unauthorized_visible":0,"invalid_promises":0}
    assert replay["sources"]==[verification["id"]]
    review(client,pid,"runtime-outcome")
    assert client.get(base+"/workflow").json()["current_step"]=="next-change"
    # A later uncommitted change must not inherit the successful comparison.
    path=Path(p["repository"])/"readmodel.py"
    path.write_text(path.read_text(encoding="utf-8")+"\n# changed after verification\n",encoding="utf-8")
    assert client.post(base+"/property/replay",json={"confirmed":True}).status_code==400


def test_property_drafts_require_confirmation_and_stale_prototypes_reject(client):
    p=new_case(client);pid=p["id"];base=f"/api/projects/{pid}"
    assert client.post(base+"/property/prototypes",json={"specification_id":"missing"}).status_code==409
    assert client.post(base+"/property/apply-fix",json={"confirmed":True}).status_code==400
    for step in ["project-context","problem-evidence","specification"]:review(client,pid,step)
    spec=client.get(base+"/property").json()["specification_id"]
    session=post(client,base+"/property/prototypes",{"specification_id":spec})
    other=new_case(client)["id"]
    assert client.post(f"/api/projects/{other}/property/prototypes/{session['id']}/actions",json={"actor":"resident-a","event":"submit","title":"x","location":"y"}).status_code==400
    review(client,pid,"problem-evidence");review(client,pid,"specification")
    assert client.post(base+f"/property/prototypes/{session['id']}/actions",json={"actor":"resident-a","event":"submit","title":"x","location":"y"}).status_code==409


def test_property_domain_permissions_and_terminal_states():
    system=MaintenanceSystem()
    tid=system.act("resident-a","submit",title="漏水",location="1 栋")["id"]
    system.act("dispatcher","accept",tid)
    system.act("dispatcher","assign",tid)
    for actor,event in [("resident-a","cancel"),("worker-b","start"),("resident-b","view")]:
        with pytest.raises(ValueError):system.act(actor,event,tid)
    system.act("worker-a","start",tid)
    with pytest.raises(ValueError):system.act("worker-a","complete",tid)
    system.act("worker-a","set_contact",tid,at=600,contact_at=1500)
    system.act("worker-a","complete",tid,at=610,result="维修完成")
    assert system.state["tickets"][0]["expected_contact"] is None
    system.act("resident-a","reopen",tid,at=620,result="仍在漏水")
    assert system.state["tickets"][0]["status"]=="processing"
