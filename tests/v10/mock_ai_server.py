"""Local deterministic OpenAI-compatible server fixture for browser AI E2E."""
import json
import os
import tempfile
from types import SimpleNamespace
from pathlib import Path
import httpx
_tmp=Path(tempfile.mkdtemp(prefix="intentflow-e2e-"))
# Importing the module creates its default app too. Keep that incidental app
# away from the user's live database, as well as the actual browser fixture.
os.environ.setdefault("INTENTFLOW_DATA_DIR", str(_tmp / "incidental-app"))
from apps.api.main import create_app
from intentflow_core.property_case import reference_draft

CONTEXT={"stakeholders":["students"],"system_boundary":"campus enrollment","core_modules":["enrollment"],"business_objects":["activity","member"],"repository_structure":["enrollment.py","tests/"],"workflow":"browse then enroll","constraints":["preserve auth"],"unknown_questions":["peak concurrency"]}
PROBLEM={"title":"Capacity race","problem_statement":"Concurrent enrollment exceeds capacity","supporting_evidence":["recorded 34 for capacity 30"],"affected_area":"enrollment","unknown_questions":["production concurrency"],"rationale":"records and code show a check-write race","observation":"34 members at capacity 30","affected_users":"students","current_state":"overbooked","expected_state":"at most capacity","sufficiency":"reproducible with concurrent test","impact":"insufficient seats"}
SPEC={"title":"Capacity specification","user_need":"reliable enrollment","functional_requirements":["never exceed capacity"],"quality_requirements":["concurrency safe"],"business_rules":["members <= capacity"],"constraints":["preserve authentication"],"success_criteria":["concurrent test passes"],"why_change":"observed overbooking","decision":"GO"}
INTENT={"title":"Capacity intent","goal":"serialize capacity check and add","allowed_scope":["enrollment.py"],"protected_scope":["auth.py"],"protected_behavior":["authentication remains unchanged"],"invariants":["member count never exceeds capacity"],"acceptance":["42 concurrent attempts stay at 30"],"acceptance_criteria":["42 concurrent attempts stay at 30"],"preservation_tests":[["{python}","-m","unittest","discover","-s","tests"]],"invariant_tests":[["{python}","-c","from enrollment import Activity; a=Activity(1); assert a.capacity==1"]],"acceptance_tests":[["{python}","-c","from enrollment import Activity; from concurrent.futures import ThreadPoolExecutor; a=Activity(30); p=ThreadPoolExecutor(42); list(p.map(a.enroll,map(str,range(42)))); assert len(a.members)<=30"]],"field_target":["actual <= 30"],"open_questions":["lock contention"],"rationale":"smallest scope that covers the race"}
OUTCOME={"title":"Outcome","effect_gap":"target met in observed run","new_problem":"","recommended_action":"CLOSE","issue_scope":"BACKLOG","rationale":"verification and runtime metric passed"}
feedback_attempts = {}

def handler(request:httpx.Request):
    body=json.loads(request.content); messages=body["messages"]
    if "Return exactly" in messages[-1]["content"]: output={"connection":"ok"}
    else:
        system=messages[0]["content"]
        inputs=json.loads(messages[-1]["content"])
        property_case=inputs.get("project_context",{}).get("project",{}).get("details",{}).get("example_kind")=="property-management"
        schema=json.loads(system.rsplit("OUTPUT_SCHEMA:\n",1)[1])
        properties=schema.get('properties',{})
        if 'suggestions' in properties:
            model = body['model']
            feedback_attempts[model] = feedback_attempts.get(model, 0) + 1
            if model == 'browser-feedback-retry' and feedback_attempts[model] == 1:
                return httpx.Response(429, json={'error':'simulated rate limit'})
            return httpx.Response(200, json={'choices':[{'message':{'content':json.dumps({
                'suggestions':['请把引文限定在实际观察到的结果和记录范围内。']},ensure_ascii=False)}}]})
        skill="project-understanding" if 'stakeholders' in properties else "evidence-analysis" if 'problem_statement' in properties else "requirement-engineering" if 'user_need' in properties else "intent-design" if 'allowed_scope' in properties else "outcome-evaluation"
        if property_case:
            service=SimpleNamespace(project=lambda _: SimpleNamespace(details=inputs["project_context"]["project"]["details"]))
            output={**reference_draft(skill,service,None,sources=inputs.get('sources',[])),"_rationale":"离线测试替身，只依据本轮输入生成候选；不代表真实模型可用。"}
        else:
            output=CONTEXT if skill=="project-understanding" else PROBLEM if skill=="evidence-analysis" else SPEC if skill=="requirement-engineering" else INTENT if skill=="intent-design" else OUTCOME
    return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(output)}}]})

app=create_app("sqlite:///"+(_tmp/"db.sqlite").as_posix(),_tmp/"data",httpx.Client(transport=httpx.MockTransport(handler)))

from tests.v35.event_browser_fixture import install
install(app, _tmp / "data")
from tests.v40.independent_browser_fixture import install as install_independent_fixture
install_independent_fixture(app, _tmp / "data")
