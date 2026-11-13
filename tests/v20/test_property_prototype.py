"""Integration acceptance for round isolation, draft gate and actual code execution."""
from pathlib import Path
from copy import deepcopy
import json, shutil
import pytest
from fastapi.testclient import TestClient
from apps.api.main import create_app
from adapters.git import git

ROOT=Path(__file__).resolve().parents[2]

@pytest.fixture
def client(tmp_path):
    app=create_app('sqlite:///'+(tmp_path/'teaching.db').as_posix(),tmp_path/'data')
    with TestClient(app) as c:
        yield c
    app.state.engine.dispose()

def post(c,path,body,expected=200):
    r=c.post(path,json=body)
    assert r.status_code==expected,(path,r.status_code,r.text)
    return r.json()

def project(c):
    return post(c,'/api/projects',{'name':'独立教学验收','mode':'property'},201)

def candidate(c,pid,step):
    return post(c,f'/api/projects/{pid}/workflow/{step}/runs',{'mode':'manual'},201)

def review(c,pid,run,expected=200,output=None):
    skills=c.get('/api/skills').json()
    checks=next(s['checklist'] for s in skills if s['id']==run['skill_id'])
    return post(c,f"/api/projects/{pid}/runs/{run['id']}/review",{
        'decision':'accept','output':output if output is not None else run['suggestion'],'checklist':[True]*len(checks)},expected)

def prototype(c,pid,run):
    base=f'/api/projects/{pid}/property'
    post(c,base+'/requirement-draft',{'requirement_run_id':run['id'],'output':run['suggestion']})
    session=post(c,base+'/prototypes',{'requirement_run_id':run['id']},201)
    tid=''
    for step in session['content']['steps']:
        extra={k:step[k] for k in ['result','contact_at','assignee','location'] if k in step}
        if 'title_input' in step:extra['title']=step['title_input']
        result=post(c,base+f"/prototypes/{session['id']}/actions",{'actor':step['actor'],'event':step['event'],'ticket_id':step.get('ticket_id') or tid,**extra})
        assert result['accepted']==step['accepted']
        if step['event']=='submit' and result['accepted']:tid=result['session']['content']['state']['tickets'][-1]['id']
    post(c,base+f"/prototypes/{session['id']}/findings",{'findings':'体验确认非负责人和空结果必须拒绝；保留原草稿的角色状态规则。'})
    return session

def test_prototype_is_bound_to_exact_draft(client):
    p=project(client);pid=p['id'];base=f'/api/projects/{pid}'
    for step in ['project-context','problem-evidence']:
        review(client,pid,candidate(client,pid,step))
    r=candidate(client,pid,'specification');session=prototype(client,pid,r)
    changed=deepcopy(r['suggestion']);changed['user_need']+='；修改后的验收解释'
    post(client,base+'/property/requirement-draft',{'requirement_run_id':r['id'],'output':changed})
    post(client,base+f"/property/prototypes/{session['id']}/actions",{'actor':'resident-a','event':'view','ticket_id':'BX-001'},409)
    review(client,pid,r,400,changed)
    post(client,base+'/property/prototypes',{'specification_id':'unapproved'},422)


@pytest.mark.parametrize('value',[True,False,630.0,'630'])
def test_prototype_api_rejects_time_coercion(client,value):
    pid=project(client)['id']
    base=f'/api/projects/{pid}'
    for step in ['project-context','problem-evidence']:review(client,pid,candidate(client,pid,step))
    r=candidate(client,pid,'specification')
    session=post(client,base+'/property/prototypes',{'requirement_run_id':r['id']},201)
    post(client,base+f"/property/prototypes/{session['id']}/actions",{'actor':'worker-a','event':'set_contact','ticket_id':'BX-001','contact_at':value},422)


def test_requirement_confirmation_requires_current_experience(client):
    pid=project(client)['id']
    for step in ['project-context','problem-evidence']:review(client,pid,candidate(client,pid,step))
    run=candidate(client,pid,'specification')
    review(client,pid,run,400)
    prototype(client,pid,run)
    review(client,pid,run)
