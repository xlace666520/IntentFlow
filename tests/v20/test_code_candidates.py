"""Code preview and apply keep provenance, scope and actual local commits."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import httpx
import pytest
from adapters.git import git
from adapters.llm.openai_compatible import OpenAICompatibleProvider
from intentflow_core.models import EngineeringDraft, SkillRun, Project
from intentflow_core.case_contracts import definition,candidate_errors
from test_property_prototype import client,project,candidate,review,prototype,post,ROOT
def prepare(c,pid):
    for step in ['project-context','problem-evidence']:
        review(c,pid,candidate(c,pid,step))
    requirement=candidate(c,pid,'specification')
    review(c,pid,requirement,400)
    prototype(c,pid,requirement)
    review(c,pid,requirement)
    design=candidate(c,pid,'engineering-intent')
    review(c,pid,design)
    objects=c.get(f'/api/projects/{pid}/artifacts').json()
    intent=next(a for a in reversed(objects) if a['kind']=='EngineeringIntent')
    return post(c,f'/api/projects/{pid}/changes',{'intent_id':intent['id']},201)


def test_code_preview_rejects_protected_path_and_does_not_touch_repository(client):
    p=project(client);pid=p['id'];prepare(client,pid);repo=Path(p['repository']);head=git(repo,'rev-parse','HEAD').strip()
    for name in ['run_demo.py','tests/test_workflow.py','../escape.py','C:/escape.py']:
        result=client.post(f'/api/projects/{pid}/property/code/preview',json={'mode':'manual','files':{name:'print(1)\n'}})
        assert result.status_code==400,(name,result.text)
    bad=client.post(f'/api/projects/{pid}/property/code/preview',json={'mode':'manual','files':{'round1_tasks.py':'def broken('}})
    assert bad.status_code==400 and '语法错误' in bad.text
    assert git(repo,'rev-parse','HEAD').strip()==head and not git(repo,'status','--porcelain').strip()


def test_reference_and_manual_changes_create_real_idempotent_commits(client):
    p=project(client);pid=p['id'];change=prepare(client,pid);repo=Path(p['repository']);base=f'/api/projects/{pid}/property/code'
    preview=post(client,base+'/preview',{'mode':'reference'},201)
    assert preview['content']['diff'] and not git(repo,'status','--porcelain').strip()
    applied=post(client,base+f"/{preview['id']}/apply",{'confirmed':True})
    again=post(client,base+f"/{preview['id']}/apply",{'confirmed':True})
    assert again['content']['final_commit']==applied['content']['final_commit']
    assert applied['content']['final_commit']!=change['data']['baseline_commit']
    current=(repo/'round1_tasks.py').read_text(encoding='utf-8')
    manual=post(client,base+'/preview',{'mode':'manual','files':{'round1_tasks.py':current+'\n# 页面手动修订记录\n'}},201)
    user_content=current+'\n# 学生的未提交修改\n';(repo/'round1_tasks.py').write_text(user_content,encoding='utf-8')
    assert client.post(base+f"/{manual['id']}/apply",json={'confirmed':True}).status_code==409
    assert (repo/'round1_tasks.py').read_text(encoding='utf-8')==user_content


def test_model_code_preview_preserves_candidate_and_obeys_same_scope(client,monkeypatch):
    from intentflow_core.service import Service
    content=(ROOT/'intentflow_core/reference_solutions/round-01/round1_tasks.py').read_text(encoding='utf-8')
    provider=SimpleNamespace(attempts=[{'attempt':1,'output':{'files':[{'path':'round1_tasks.py','content':content}]}}])
    provider.suggest=lambda skill,inputs:({'files':[{'path':'round1_tasks.py','content':content}]},'按本轮三项任务修改')
    monkeypatch.setattr(Service,'project_provider',lambda self,pid:provider)
    p=project(client);pid=p['id'];prepare(client,pid)
    preview=post(client,f'/api/projects/{pid}/property/code/preview',{'mode':'model'},201)
    assert preview['content']['generation_attempts']==provider.attempts
    assert preview['content']['rationale']=='按本轮三项任务修改'
    assert not git(Path(p['repository']),'status','--porcelain').strip()


def test_failed_code_generation_keeps_attempts_without_touching_case(client,monkeypatch):
    from intentflow_core.service import Service
    class FailedProvider:
        attempts=[{'attempt':1,'raw_response':'invalid response','parse_error':'invalid JSON'}]
        def suggest(self,*args):raise ValueError('invalid JSON')
    monkeypatch.setattr(Service,'project_provider',lambda self,pid:FailedProvider())
    p=project(client);pid=p['id'];prepare(client,pid);repo=Path(p['repository']);head=git(repo,'rev-parse','HEAD')
    result=client.post(f'/api/projects/{pid}/property/code/preview',json={'mode':'model'})
    assert result.status_code==400 and '记录编号' in result.text
    drafts=client.get(f'/api/projects/{pid}/property/code/records').json()
    failure=next(d for d in drafts if d['kind']=='CODE_GENERATION')
    assert failure['status']=='ERROR' and failure['content']['generation_attempts']==FailedProvider.attempts
    assert git(repo,'rev-parse','HEAD')==head and not git(repo,'status','--porcelain').strip()


def test_code_candidate_scope_and_python_syntax_participate_in_provider_retry():
    contract={**definition(1),'strict':True}
    bad={'files':[{'path':'tests/fixtures.py','content':'def broken('}]}
    errors=candidate_errors('code-change',bad,contract)
    assert {e['field'] for e in errors}=={'files[0].path','files[0].content'}
    good={'files':[{'path':'round1_tasks.py','content':'# valid Python candidate\n'}]}
    assert not candidate_errors('code-change',good,contract)
