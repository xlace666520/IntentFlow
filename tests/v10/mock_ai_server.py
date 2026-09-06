"""Local deterministic OpenAI-compatible server fixture for browser AI E2E."""
import json
import tempfile
from pathlib import Path
import httpx
from apps.api.main import create_app

CONTEXT={"stakeholders":["students"],"system_boundary":"campus enrollment","core_modules":["enrollment"],"business_objects":["activity","member"],"repository_structure":["enrollment.py","tests/"],"workflow":"browse then enroll","constraints":["preserve auth"],"unknown_questions":["peak concurrency"]}
PROBLEM={"title":"Capacity race","problem_statement":"Concurrent enrollment exceeds capacity","supporting_evidence":["recorded 34 for capacity 30"],"affected_area":"enrollment","unknown_questions":["production concurrency"],"rationale":"records and code show a check-write race","observation":"34 members at capacity 30","affected_users":"students","current_state":"overbooked","expected_state":"at most capacity","sufficiency":"reproducible with concurrent test","impact":"insufficient seats"}
SPEC={"title":"Capacity specification","user_need":"reliable enrollment","functional_requirements":["never exceed capacity"],"quality_requirements":["concurrency safe"],"business_rules":["members <= capacity"],"constraints":["preserve authentication"],"success_criteria":["concurrent test passes"],"why_change":"observed overbooking","decision":"GO"}
INTENT={"title":"Capacity intent","goal":"serialize capacity check and add","allowed_scope":["enrollment.py"],"protected_scope":["auth.py"],"protected_behavior":["authentication remains unchanged"],"invariants":["member count never exceeds capacity"],"acceptance":["42 concurrent attempts stay at 30"],"acceptance_criteria":["42 concurrent attempts stay at 30"],"preservation_tests":[["{python}","-m","unittest","discover","-s","tests"]],"invariant_tests":[["{python}","-c","from enrollment import Activity; a=Activity(1); assert a.capacity==1"]],"acceptance_tests":[["{python}","-c","from enrollment import Activity; from concurrent.futures import ThreadPoolExecutor; a=Activity(30); p=ThreadPoolExecutor(42); list(p.map(a.enroll,map(str,range(42)))); assert len(a.members)<=30"]],"field_target":["actual <= 30"],"open_questions":["lock contention"],"rationale":"smallest scope that covers the race"}
OUTCOME={"title":"Outcome","effect_gap":"target met in observed run","new_problem":"","recommended_action":"CLOSE","rationale":"verification and runtime metric passed"}

def handler(request:httpx.Request):
    body=json.loads(request.content); messages=body["messages"]
    if "Return exactly" in messages[-1]["content"]: output={"connection":"ok"}
    else:
        system=messages[0]["content"]
        output=CONTEXT if '"stakeholders"' in system else PROBLEM if '"problem_statement"' in system else SPEC if '"user_need"' in system else INTENT if '"allowed_scope"' in system else OUTCOME
    return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(output)}}]})

_tmp=Path(tempfile.mkdtemp(prefix="intentflow-e2e-"))
app=create_app("sqlite:///"+(_tmp/"db.sqlite").as_posix(),_tmp/"data",httpx.Client(transport=httpx.MockTransport(handler)))
