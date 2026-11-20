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
        extra={k:step[k] for k in ['result','contact_at','assignee','location','at'] if k in step}
        if 'title_input' in step:extra['title']=step['title_input']
        result=post(c,base+f"/prototypes/{session['id']}/actions",{'actor':step['actor'],'event':step['event'],'ticket_id':step.get('ticket_id') or tid,**extra})
        assert result['accepted']==step['accepted']
        if step['event']=='submit' and result['accepted']:tid=result['session']['content']['state']['tickets'][-1]['id']
    post(c,base+f"/prototypes/{session['id']}/findings",{'findings':'体验确认非负责人和空结果必须拒绝；保留原草稿的角色状态规则。'})
    return session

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

def commit_changes(repo,message):
    git(repo,'add','.')
    git(repo,'-c','user.name=Teaching Acceptance','-c','user.email=test@intentflow.invalid','commit','-m',message+'\n\nAssisted-by: Codex (autonomous)')

def implement(repo,number):
    """Test-only work simulation using the same versioned reference resources as the UI."""
    source=ROOT/'intentflow_core/reference_solutions'/f'round-{number:02}'
    for path in source.rglob('*.py'):
        target=repo/path.relative_to(source);target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(path.read_bytes())
    commit_changes(repo,f'完成第{number}轮任务')


def finish(c,pid,change):
    base=f'/api/projects/{pid}'
    post(c,base+f"/property/changes/{change['id']}/finalize",{'confirmed':True,'final_commit':'HEAD'})
    result=post(c,base+f"/changes/{change['id']}/verify",{'execute_tests':True,'final_commit':'HEAD'})
    assert result['data']['status']=='PASS',result
    runtime=post(c,base+'/property/replay',{'confirmed':True})
    assert runtime['data']['metrics']['core_closed']==1
    assert runtime['data']['metrics']['persistence_ok']==1
    assert runtime['data']['source']=='受控业务代码执行'
    review(c,pid,candidate(c,pid,'runtime-outcome'))
    return runtime

def test_material_isolation_and_locked_access(client):
    p=project(client);pid=p['id'];base=f'/api/projects/{pid}'
    objects=client.get(base+'/artifacts').json()
    assert len(objects)==8
    assert all(a['data']['teaching_round']==1 for a in objects)
    assert not (Path(p['repository'])/'case-materials').exists()
    assert not (Path(p['repository'])/'tests/test_round02.py').exists()
    for number in [2,3,4]:
        assert client.get(base+f'/property/rounds/{number}/materials').status_code==409
    payload=client.get(base+'/workflow/project-context/input').text
    assert 'D3-02' not in payload and 'M4-01' not in payload and 'F2-01' not in payload
    post(client,base+'/property/rounds/close',{'confirmed':True,'expected_round':1,'summary':'没有实现和验证时不应允许结束第一轮，保留未完成状态。'},400)
    post(client,base+'/property/rounds/start-next',{'confirmed':True,'expected_round':1},409)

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


def test_material_catalog_paths_and_versions():
    base=ROOT/'examples/property-management/case-materials'
    catalog=json.loads((base/'catalog.json').read_text(encoding='utf-8'))
    assert len(catalog)==33
    for item in catalog:
        path=(base/item['file']).resolve()
        assert path.is_relative_to(base/f"round-{item['round']:02}")
        expected='property-materials-1.2' if item['round'] in (3,4) and item['file'].endswith('.md') else 'property-materials-1.1'
        assert path.exists() and item['version']==expected
    from intentflow_core.release import VERSION
    assert VERSION==json.loads((ROOT/'apps/web/package.json').read_text(encoding='utf-8'))['version']

def test_initial_starter_reports_real_missing_implementation(client):
    p=project(client)
    result=post(client,f"/api/projects/{p['id']}/property/baseline-check",{'confirmed':True})
    assert result['content']['exit_code']!=0
    assert 'NotImplementedError' in result['content']['output']
    assert '任务 A' in result['content']['output']
    assert 'Ran 12 tests' in result['content']['output']

def test_new_problem_invalidates_old_downstream_results(client):
    p=project(client);pid=p['id'];base=f'/api/projects/{pid}'
    change=prepare(client,pid);implement(Path(p['repository']),1);finish(client,pid,change)
    assert client.get(base+'/property/rounds').json()['completion']['ready']
    review(client,pid,candidate(client,pid,'problem-evidence'))
    assert not client.get(base+'/property/rounds').json()['completion']['ready']
    objects=client.get(base+'/artifacts').json()
    assert not any(a['kind']=='Verification' and a['current_iteration'] for a in objects)
    post(client,base+'/property/rounds/close',{'confirmed':True,'expected_round':1,'summary':'新的问题确认后，旧版本验证和运行不能直接替代本轮新需求成果。'},400)

def test_contract_cannot_omit_released_tests(client):
    p=project(client);pid=p['id']
    for step in ['project-context','problem-evidence']: review(client,pid,candidate(client,pid,step))
    r=candidate(client,pid,'specification');prototype(client,pid,r);review(client,pid,r)
    design=candidate(client,pid,'engineering-intent')
    bad=deepcopy(design['suggestion']);bad['acceptance_tests']=[]
    review(client,pid,design,400,bad)

def test_runtime_cannot_reuse_pass_after_worktree_changes(client):
    p=project(client);pid=p['id'];base=f'/api/projects/{pid}'
    change=prepare(client,pid);repo=Path(p['repository']);implement(repo,1);finish(client,pid,change)
    task=repo/'round1_tasks.py'
    task.write_text(task.read_text(encoding='utf-8')+'\n# 尚未提交的新修改\n',encoding='utf-8')
    post(client,base+'/property/replay',{'confirmed':True},400)
    state=client.get(base+'/workflow').json()
    assert next(s for s in state['steps'] if s['id']=='verification')['status']!='completed'
    assert not client.get(base+'/property/rounds').json()['completion']['ready']

def test_model_request_contains_only_current_round_materials(client):
    from sqlalchemy.orm import Session
    from types import SimpleNamespace
    from intentflow_core.service import Service
    from intentflow_core.property_case import reference_draft
    p=project(client);captured=[]
    with Session(client.app.state.engine) as session:
        service=Service(session,Path(p['repository']).parents[1],ROOT)
        class OfflineProvider:
            identity=SimpleNamespace(provider='offline-test',model='no-network')
            def suggest(self,skill,inputs):
                captured.append(deepcopy(inputs))
                return reference_draft(skill['id'],service,p['id']), '离线测试替身'
        service.start_workflow_skill(p['id'],'project-context','llm',OfflineProvider())
        session.commit()
    assert len(captured)==1
    assert all(a['data']['teaching_round']==1 for a in captured[0]['sources'])
    payload=json.dumps(captured,ensure_ascii=False)
    assert not any(marker in payload for marker in ['F2-01','D3-02','M4-01','round-02/','round-03/','round-04/'])
    assert 'case-materials' not in captured[0]['project_context']['repository']['files']

def test_verification_explanation_is_visible_only_in_its_round(client):
    from sqlalchemy.orm import Session
    from types import SimpleNamespace
    from intentflow_core.service import Service
    from intentflow_core.versioning import VersionConflict
    p=project(client);pid=p['id'];base=f'/api/projects/{pid}';repo=Path(p['repository'])
    change=prepare(client,pid);implement(repo,1);runtime=finish(client,pid,change)
    verification_id=runtime['sources'][0]
    class OfflineExplanation:
        identity=SimpleNamespace(provider='offline-test',model='no-network')
        def suggest(self,skill,inputs):
            assert inputs['project_context']['project']['details']['teaching_round']==1
            return {'explanation':'当前提交完成已约定测试，真实业务收益尚未观察。'},'离线测试替身'
    with Session(client.app.state.engine) as session:
        service=Service(session,repo.parents[1],ROOT)
        service.explain_verification(pid,verification_id,OfflineExplanation());session.commit()
    assert any(r['skill_id']=='verification-explanation' for r in client.get(base+'/runs').json())
    assert any(s['output'].get('explanation') for s in client.get(base+'/suggestions').json())
    post(client,base+'/property/rounds/close',{'confirmed':True,'expected_round':1,'summary':'首轮实现、验证与运行齐备；验证解释只是离线辅助，真实用户效果没有验收。'})
    post(client,base+'/property/rounds/start-next',{'confirmed':True,'expected_round':1})
    assert client.get(base+'/suggestions').json()==[]
    with Session(client.app.state.engine) as session:
        service=Service(session,repo.parents[1],ROOT)
        with pytest.raises(VersionConflict):
            service.explain_verification(pid,verification_id,OfflineExplanation())


def test_full_four_round_lifecycle_and_restart(client,tmp_path):
    p=project(client);pid=p['id'];base=f'/api/projects/{pid}';repo=Path(p['repository'])
    first_evidence=client.get(base+'/artifacts').json()[0]['id']
    post_body={'revision':0,'content':{'attempt':'第一轮学习记录','evidence':'初始访谈','reflection':'区分模拟和实际运行','checked':[]}}
    assert client.put(base+'/learning/project-context',json=post_body).status_code==200
    for number in range(1,5):
        if number==3:
            from tests.v20.test_decision_options import preview
            from tests.v20.test_decision_apply_recovery import apply
            apply(client,pid,preview(client,pid,'A').json())
        change=prepare(client,pid)
        stages=client.get(base+'/workflow').json()['steps']
        assert next(s for s in stages if s['id']=='software-change')['status']!='completed'
        post(client,base+f"/property/changes/{change['id']}/finalize",{'confirmed':True,'final_commit':'HEAD'},400)
        implement(repo,number)
        post(client,base+f"/changes/{change['id']}/verify",{'execute_tests':True,'final_commit':'HEAD'},400)
        runtime=finish(client,pid,change)
        assert runtime['data']['after']['round']==number
        result=post(client,base+'/property/rounds/close',{'confirmed':True,'expected_round':number,
            'summary':f'第{number}轮完成约定实现，当前提交测试与业务运行通过；真实用户效果和生产能力未验证。'})
        assert result['rounds'][number-1]['status']=='COMPLETED'
        assert result['rounds'][number-1]['snapshot']['code_commit']
        frozen=client.get(base+f'/teaching/rounds/{number}').json()
        assert frozen['readonly'] is True
        assert frozen['round']['snapshot']['code_commit']==result['rounds'][number-1]['snapshot']['code_commit']
        assert all(a['data']['teaching_round']==number for a in frozen['artifacts'])
        if number<4:assert client.get(base+f'/teaching/rounds/{number+1}').status_code==409
        assert all(s['status']=='completed' for s in client.get(base+'/workflow').json()['steps'])
        post(client,base+'/evidence',{'title':'不应写入冻结轮','type':'Document','content':'x'},409)
        if number<4:
            next_state=post(client,base+'/property/rounds/start-next',{'confirmed':True,'expected_round':number})
            assert next_state['current_round']==number+1
            assert (repo/f'tests/test_round{number+1:02}.py').exists()
            if number+1<4: assert not (repo/f'tests/test_round{number+2:02}.py').exists()
            assert client.get(base+'/learning').json()==[]
            active=client.get(base+'/artifacts').json()
            assert all(a['data']['teaching_round']==number+1 for a in active)
            assert len(active)==(10 if number+1==3 else 8)
            post(client,base+'/runs',{'skill_id':'evidence-analysis','mode':'manual','sources':[first_evidence]},409)
            assert len(client.get(base+f'/property/rounds/{number}/materials').json())==(10 if number==3 else 8)
    post(client,base+'/property/rounds/start-next',{'confirmed':True,'expected_round':4},409)
    # Stop the first service before starting another against the same data root.
    client.__exit__(None,None,None)
    try:
        other=create_app('sqlite:///'+(tmp_path/'teaching.db').as_posix(),tmp_path/'data')
        with TestClient(other) as restored:
            restored_state=restored.get(base+'/property/rounds').json()
            assert restored_state['current_round']==4
            assert all(r['status']=='COMPLETED' for r in restored_state['rounds'])
            assert all(a['data']['teaching_round']==4 for a in restored.get(base+'/artifacts').json())
        other.state.engine.dispose()
    finally:
        client.__enter__()
