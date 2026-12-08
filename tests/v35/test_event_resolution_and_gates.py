"""Resolution links a current execution to the required final event chain."""
from adapters.git import commit, git
from shutil import copyfile

import pytest
from apps.api.main import ROOT
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning
from tests.v20.test_decision_options import decision_case
from tests.v20.test_property_rounds import run_official
from tests.v35.test_event_replay_and_recovery import install_case_code, prepare_round4
from tests.v35.test_event_triggers_and_contracts import move_to_round_four, path, trigger


def test_resolve_requires_current_execution_and_invalidates_after_a_new_commit(decision_case):
    client,pid,repo,event,fixed,basis = prepare_round4(decision_case)
    base = f'{path(pid)}/{event["id"]}'
    replay = client.post(base+'/replays',json={'fixed_commit':fixed,'expected_basis':basis,'request_id':'resolve-replay'})
    assert replay.status_code == 201
    body = {'execution_id':replay.json()['id'],'expected_basis':basis,'request_id':'resolve-event',
            'explanation':'固定提交显示返修后清除了旧安排，并保留了原有维修历史及恢复记录。'}
    result = client.post(base+'/resolve',json=body)
    assert result.status_code == 200, result.text
    assert result.json()['content']['status'] == 'RESOLVED'
    unchanged=client.post(base+'/resolve',json=body)
    assert unchanged.status_code == 200
    new_path=repo/'learner_tests'/'update.md'
    new_path.parent.mkdir(exist_ok=True)
    new_path.write_text('补充后续核对记录',encoding='utf-8')
    git(repo,'add','--','learner_tests/update.md')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','新的学生提交')
    assert commit(repo,'HEAD')!=fixed
    now=client.get(path(pid)).json()
    assert not now['required_checks'][1]['passed']


def test_baseline_change_marks_event_stale_and_rebase_preserves_trigger_basis(decision_case):
    client,pid,_,event,fixed,_ = prepare_round4(decision_case)
    factory = decision_case[2]
    with factory.begin() as session:
        version=Versioning(session)
        version.confirm(pid,version.ensure(pid).baseline_id,[],'修订第四轮工程依据',code_commit=fixed)
    state=client.get(path(pid)).json()
    current=state['instances'][0]
    assert current['content']['status'] == 'STALE'
    endpoint=f'{path(pid)}/{event["id"]}/rebase'
    result=client.post(endpoint,json={'expected_basis':state['basis'],'request_id':'event-rebase',
        'confirmed':True,'reason':'已核对新工程依据与原事件范围，继续处理当前版本。'})
    assert result.status_code == 200, result.text
    assert result.json()['content']['trigger_basis'] == event['content']['trigger_basis']
    assert result.json()['content']['resolution_basis'] == state['basis']
    assert result.json()['content']['status'] == 'OPEN'


@pytest.mark.parametrize('option',['A','B','C'])
def test_both_required_events_resolve_and_round_closes_with_regressions(decision_case,option):
    client,pid,repo,factory=move_to_round_four(decision_case,option)
    base=path(pid)
    business_response=trigger(client,pid,f'EVT-{option}-CHG-01')
    anomaly_response=trigger(client,pid,f'EVT-{option}-ERR-02',name='event-trigger-anomaly')
    assert business_response.status_code == 201, business_response.text
    assert anomaly_response.status_code == 201, anomaly_response.text
    business=business_response.json()
    pending=anomaly_response.json()
    assert not any(item['passed'] for item in client.get(base).json()['required_checks'])
    expected=client.get(base).json()['basis']
    preview_path=f'{base}/{business["id"]}/contract-previews'
    preview=client.post(preview_path,json={'expected_basis':expected}).json()
    response=client.post(f'{preview_path}/{preview["preview_id"]}/apply',json={
        'expected_basis':expected,'confirmed':True,'request_id':'two-events-contract'})
    assert response.status_code == 201, response.text
    install_case_code(repo)
    reference=ROOT/'intentflow_core/reference_solutions'
    if option!='A':
        for src in (reference/f'option-{option}'/'round-04').glob('*.py'):
            copyfile(src,repo/src.name)
    for src in (reference/'maintenance'/option).glob('*.py'):
        copyfile(src,repo/src.name)
    for number in range(2,5):
        name=f'test_round{number:02}.py'
        copyfile(ROOT/'intentflow_core/teaching_tests'/name,repo/'tests'/name)
    git(repo,'add','--','.')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','第四轮维护验收参考实现')
    fixed=commit(repo,'HEAD')
    official=run_official(repo)
    assert official.returncode == 0, official.stdout+official.stderr

    with factory.begin() as session:
        service=Service(session,decision_case[3],ROOT)
        sources=[]
        for kind in ('Context','Problem','Specification','EngineeringIntent'):
            sources=[service.put(pid,kind,'回归前置成果',{},sources).id]
        change=service.put(pid,'ChangeRecord','已登记最终提交',{'final_commit':fixed,'baseline_commit':expected['code_commit'],
            'implementation_submitted':True},sources)
        verified=service.put(pid,'Verification','固定提交正式回归',{'final_commit':fixed,'status':'PASS'},[change.id],actor='deterministic-engine')
        runtime=service.put(pid,'RuntimeEvidence','本轮运行证据',{'source':'受控业务代码执行','code_commit':fixed,
            'metrics':{'core_closed':1,'persistence_ok':1},'after':{'persistence_scope':'current_round_state','option_id':option}},[verified.id])
        service.put(pid,'EngineeringEvaluation','人工确认评估',{'implementation_result':'PASS','field_outcome':'PASS'},[verified.id,runtime.id])
    property_path=f'/api/projects/{pid}/property'
    completion=client.get(property_path).json()['round_state']['completion']
    assert not completion['ready']
    assert all(item['passed'] for item in completion['checks'] if not item['id'].startswith('EVT-'))
    state=client.get(base).json()
    previous=next(item for item in state['instances'] if item['id']==pending['id'])
    assert previous['content']['status']=='SUPERSEDED'
    for index,instance in enumerate(item for item in state['instances'] if not item['content']['successor_id']):
        endpoint=f'{base}/{instance["id"]}'
        replay=client.post(endpoint+'/replays',json={'expected_basis':state['basis'],'fixed_commit':fixed,'request_id':f'six-replay-{index}'})
        assert replay.status_code==201 and replay.json()['content']['status']=='SUCCEEDED', replay.text
        resolved=client.post(endpoint+'/resolve',json={'expected_basis':state['basis'],'execution_id':replay.json()['id'],
            'request_id':f'six-resolution-{index}','explanation':'核对固定提交中的当前合同和确定性重放结果，必要检查全部通过。'})
        assert resolved.status_code==200, resolved.text
    closed=client.post(property_path+'/rounds/close',json={'expected_round':4,'confirmed':True,
        'summary':'第四轮维护事件均按当前固定提交处置完成，全部回归检查通过。'})
    assert closed.status_code==200, closed.text
    assert closed.json()['rounds'][3]['status']=='COMPLETED'
