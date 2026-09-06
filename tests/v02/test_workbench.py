"""Independent no-LLM integration tests; never start Trae or specify."""
import json
from pathlib import Path
import subprocess
import sys
import pytest
from fastapi.testclient import TestClient
from apps.api.main import create_app
from intentflow_core.rules import matches, target_passed

def run_git(root, *args):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()

@pytest.fixture
def client(tmp_path):
    return TestClient(create_app("sqlite:///" + (tmp_path / "db.sqlite").as_posix(), tmp_path / "data"))

def post(c, url, body):
    r = c.post(url, json=body)
    assert r.status_code in (200,201), r.text
    return r.json()

def skill(c,pid,sid,sources,output):
    r=post(c,f"/api/projects/{pid}/runs",{"skill_id":sid,"sources":sources})
    result=post(c,f"/api/projects/{pid}/runs/{r['id']}/review",
                {"decision":"accept","output":output,"checklist":[True]*3})
    return result["created"]

PROBLEM={"title":"Observed registration discrepancy","observation":"record 34, capacity 30",
         "affected_users":"students","current_state":"34","expected_state":"30 or less",
         "sufficiency":"controlled reproduction required","impact":"seating mismatch"}
SPEC={"title":"Enrollment limits","user_need":"predictable registration",
      "functional_requirements":["enroll within capacity"],"quality_requirements":["concurrent safety"],
      "business_rules":["capacity enforced"],"constraints":["existing auth unchanged"],
      "success_criteria":["no overbooking"],"why_change":"observed mismatch","decision":"GO"}
INTENT={"title":"Registration contract","goal":"Enforce capacity","allowed_scope":["enrollment.py"],
        "protected_scope":["auth.py"],"protected_behavior":["login and cancellation"],
        "invariants":["no overbooking"],"acceptance":["stress test"],
        "preservation_tests":[["{python}","-m","unittest","discover","-s","tests"]],
        "acceptance_tests":[["{python}","-c","from enrollment import Activity; from concurrent.futures import ThreadPoolExecutor; a=Activity(30); pool=ThreadPoolExecutor(42); list(pool.map(a.enroll,map(str,range(42)))); assert len(a.members)<=30"]],
        "field_target":["actual <= 30"]}

def bootstrap(c):
    p=post(c,"/api/projects",{"name":"Test case","mode":"case"})
    pid=p["id"]
    objects=c.get(f"/api/projects/{pid}/artifacts").json()
    assert objects and all(o["kind"]=="Evidence" for o in objects)
    evidence=[o["id"] for o in objects]
    problem=skill(c,pid,"evidence-analysis",evidence,PROBLEM)[0]
    spec=skill(c,pid,"requirement-engineering",[problem],SPEC)[-1]
    intent=skill(c,pid,"intent-design",[spec],INTENT)[0]
    return p,intent

def test_empty_and_schema_gates(client):
    p=post(client,"/api/projects",{"name":"Blank"})
    pid=p["id"]
    assert client.get(f"/api/projects/{pid}/artifacts").json()==[]
    assert len(client.get("/api/skills").json())==6
    assert client.post(f"/api/projects/{pid}/runs",json={"skill_id":"requirement-engineering","sources":[]}).status_code==400
    assert client.post(f"/api/projects/{pid}/runs",json={"skill_id":"project-understanding","sources":[],"mode":"llm"}).status_code==400
    r=post(client,f"/api/projects/{pid}/runs",{"skill_id":"project-understanding"})
    assert client.post(f"/api/projects/{pid}/runs/{r['id']}/review",json={"decision":"accept","output":{},"checklist":[True]*3}).status_code==400
    post(client,f"/api/projects/{pid}/runs/{r['id']}/review",{"decision":"reject","output":{}})
    assert client.get(f"/api/projects/{pid}/artifacts").json()==[]

def test_full_cycle_and_protected_reject(client):
    p,intent=bootstrap(client)
    pid,root=p["id"],Path(p["repository"])
    change=post(client,f"/api/projects/{pid}/changes",{"intent_id":intent})
    # External development fixture only: never loaded into the application.
    code=(root/"enrollment.py").read_text(encoding="utf-8")
    code=code.replace("import time","import time\nimport threading")
    code=code.replace("self.members = set()","self.members = set()\n        self._lock = threading.Lock()")
    code=code.replace("    def enroll(self, user):","    def enroll(self, user):\n        with self._lock:\n            return self._enroll(user)\n\n    def _enroll(self, user):")
    (root/"enrollment.py").write_text(code,encoding="utf-8")
    run_git(root,"add","enrollment.py")
    run_git(root,"-c","user.name=Test","-c","user.email=test@local","commit","-m","External change")
    v=post(client,f"/api/projects/{pid}/changes/{change['id']}/verify",{"final_commit":"HEAD","execute_tests":True})
    assert v["data"]["status"]=="PASS"
    assert v["data"]["changed_files"]==["enrollment.py"]
    after=post(client,f"/api/projects/{pid}/runtime",{"title":"After","verification_id":v["id"],"content":"Observed 30; unclear failure message","metrics":{"actual":30}})
    evaluation=skill(client,pid,"outcome-evaluation",[v["id"],after["id"]],{"title":"Review","effect_gap":"capacity reached","new_problem":"unclear failure reason","recommended_action":"ADJUST","rationale":"new feedback"})
    objs=client.get(f"/api/projects/{pid}/artifacts").json()
    assert any(o["kind"]=="CandidateProblem" for o in objs)
    assert len([o for o in objs if o["kind"]=="Problem"])==1
    next_problem=skill(client,pid,"evidence-analysis",[after["id"],evaluation[-1]],{**PROBLEM,"title":"Feedback clarity"})[0]
    assert next_problem
    edges=client.get(f"/api/projects/{pid}/traceability").json()["edges"]
    assert any(e["from"]==after["id"] for e in edges)
    change2=post(client,f"/api/projects/{pid}/changes",{"intent_id":intent})
    (root/"auth.py").write_text((root/"auth.py").read_text()+"\n# unrelated modification\n",encoding="utf-8")
    run_git(root,"add","auth.py")
    run_git(root,"-c","user.name=Test","-c","user.email=test@local","commit","-m","Protected scope violation")
    v2=post(client,f"/api/projects/{pid}/changes/{change2['id']}/verify",{"final_commit":"HEAD","execute_tests":True})
    assert v2["data"]["status"]=="REJECT"
    assert v2["data"]["L1"]["protected_violations"]==["auth.py"]

def test_cross_project_and_review_replay(client):
    p,intent=bootstrap(client)
    q=post(client,"/api/projects",{"name":"Other"})
    assert client.post(f"/api/projects/{q['id']}/changes",json={"intent_id":intent}).status_code==400
    runs=client.get(f"/api/projects/{p['id']}/runs").json()
    r=runs[0]
    assert client.post(f"/api/projects/{p['id']}/runs/{r['id']}/review",json={"decision":"accept","output":PROBLEM,"checklist":[True]*3}).status_code==400

def test_rules_and_origin(client):
    assert matches(".env",".env")
    assert not matches("env",".env")
    assert not target_passed([], {})[0]
    assert not target_passed(["x == 1"],{"x":True})[0]
    assert target_passed(["x <= 30"],{"x":30})[0]
    assert client.post("/api/projects",headers={"Origin":"https://untrusted.example"},json={"name":"x"}).status_code==403
    assert client.get("/teacher-reference/answer.md").status_code==404

def test_failed_acceptance_and_commit_snapshot(client):
    p,intent=bootstrap(client)
    pid,root=p["id"],Path(p["repository"])
    change=post(client,f"/api/projects/{pid}/changes",{"intent_id":intent})
    # Dirty edits cannot make an unfixed final commit pass.
    (root/"enrollment.py").write_text("class Activity:\n    members=[]\n    def __init__(self,*a): pass\n    def enroll(self,*a): pass\n",encoding="utf-8")
    result=post(client,f"/api/projects/{pid}/changes/{change['id']}/verify",{"final_commit":"HEAD","execute_tests":True})
    assert result["data"]["status"]=="REJECT"
    assert any(r["exit_code"] != 0 for r in result["data"]["L3"])
    assert result["data"]["changed_files"]==[]

def test_protected_rename_is_detected(client):
    p,intent=bootstrap(client)
    pid,root=p["id"],Path(p["repository"])
    change=post(client,f"/api/projects/{pid}/changes",{"intent_id":intent})
    run_git(root,"mv","auth.py","auth-renamed.py")
    run_git(root,"-c","user.name=Test","-c","user.email=test@local","commit","-m","Rename protected file")
    v=post(client,f"/api/projects/{pid}/changes/{change['id']}/verify",{"final_commit":"HEAD","execute_tests":True})
    assert "auth.py" in v["data"]["L1"]["protected_violations"]
    assert v["data"]["status"]=="REJECT"

def test_proposal_gate_and_human_checklist(client):
    p=post(client,"/api/projects",{"name":"Gate","mode":"case"})
    pid=p["id"]
    evidence=client.get(f"/api/projects/{pid}/artifacts").json()[0]["id"]
    r=post(client,f"/api/projects/{pid}/runs",{"skill_id":"evidence-analysis","sources":[evidence]})
    assert client.post(f"/api/projects/{pid}/runs/{r['id']}/review",json={"decision":"accept","output":PROBLEM,"checklist":[False]*3}).status_code==400
    ids=post(client,f"/api/projects/{pid}/runs/{r['id']}/review",{"decision":"accept","output":PROBLEM,"checklist":[True]*3})["created"]
    skill(client,pid,"requirement-engineering",ids,{**SPEC,"decision":"OBSERVE"})
    objs=client.get(f"/api/projects/{pid}/artifacts").json()
    assert any(o["kind"]=="ChangeProposal" for o in objs)
    assert not any(o["kind"] in {"Requirement","Specification","EngineeringIntent"} for o in objs)

def test_persistence_and_blank_repo_link(tmp_path):
    url="sqlite:///"+(tmp_path/"persistent.db").as_posix()
    with TestClient(create_app(url,tmp_path/"data")) as c:
        p=post(c,"/api/projects",{"name":"Persist"})
        repo=tmp_path/"repo"
        repo.mkdir()
        run_git(repo,"init")
        post(c,f"/api/projects/{p['id']}/repository",{"repository":str(repo)})
    with TestClient(create_app(url,tmp_path/"data")) as c:
        restored=c.get("/api/projects").json()
        assert restored[0]["repository"]==str(repo.resolve())
        assert restored[0]["id"]==p["id"]

def test_llm_suggestions_do_not_create_facts(tmp_path):
    from intentflow_core.models import database, Artifact
    from intentflow_core.service import Service
    from sqlalchemy import select
    from apps.api.main import ROOT
    class FakeProvider:
        def suggest(self, skill, inputs):
            assert "output_schema" in skill and inputs["sources"]
            return dict(PROBLEM)
    _,factory=database("sqlite:///"+(tmp_path/"llm.db").as_posix())
    with factory.begin() as session:
        svc=Service(session,tmp_path/"data",ROOT)
        p=svc.create_project("Suggestion","", "case")
        evidence=session.scalars(select(Artifact).where(Artifact.project_id==p.id)).first()
        run=svc.start_skill(p.id,"evidence-analysis",[evidence.id],"llm",FakeProvider())
        assert run.status=="DRAFT" and run.suggestion["title"]==PROBLEM["title"]
        assert not list(session.scalars(select(Artifact).where(Artifact.kind=="Problem")))
        svc.review(p.id,run.id,"reject",{},[])
        assert not list(session.scalars(select(Artifact).where(Artifact.kind=="Problem")))

def test_outcome_close_guard(client):
    p,intent=bootstrap(client)
    pid=p["id"]
    change=post(client,f"/api/projects/{pid}/changes",{"intent_id":intent})
    v=post(client,f"/api/projects/{pid}/changes/{change['id']}/verify",{"final_commit":"HEAD","execute_tests":True})
    assert client.post(f"/api/projects/{pid}/changes/{change['id']}/verify",json={"final_commit":"HEAD","execute_tests":True}).status_code==400
    assert client.post(f"/api/projects/{pid}/runtime",json={"title":"Invalid","verification_id":v["id"],"content":"boolean is not a measured number","metrics":{"actual":True}}).status_code==422
    after=post(client,f"/api/projects/{pid}/runtime",{"title":"After","verification_id":v["id"],"content":"still 34","metrics":{"actual":34}})
    r=post(client,f"/api/projects/{pid}/runs",{"skill_id":"outcome-evaluation","sources":[v["id"],after["id"]]})
    response=client.post(f"/api/projects/{pid}/runs/{r['id']}/review",json={
        "decision":"accept","checklist":[True]*3,"output":{"title":"Close","effect_gap":"none",
        "new_problem":"","recommended_action":"CLOSE","rationale":"wishful conclusion"}})
    assert response.status_code==400
    assert not any(o["kind"]=="EngineeringEvaluation" for o in client.get(f"/api/projects/{pid}/artifacts").json())
