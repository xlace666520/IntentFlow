"""A full campus case enters the shared four-round workflow."""
from pathlib import Path

import pytest
from sqlalchemy.orm import sessionmaker

from adapters.git import commit
from intentflow_core.models import Project, TeachingRound
from tests.v20.test_property_case import candidate, post, review
from tests.v36.test_case_packages_and_sandbox import local


def create_campus(client, name='校园活动教学测试'):
    response = client.post('/api/projects',json={'name':name,'mode':'case','case_id':'campus-enrollment'})
    assert response.status_code == 201, response.text
    return response.json()


def test_campus_pins_edition_and_releases_only_round_one(local):
    client, _ = local
    project = create_campus(client)
    assert project['details']['case_version'] == 'campus-contract-1.0'
    repo = Path(project['repository'])
    assert (repo/'round1_enrollment.py').is_file()
    assert not (repo/'case-materials').exists()
    assert not (repo/'tests/test_round02.py').exists()
    base = f'/api/projects/{project["id"]}'
    current = client.get(base+'/case').json()
    assert current['case']['adapter_id'] == 'campus-enrollment'
    assert {actor['role'] for actor in current['actors']} == {'student','organizer'}
    assert len(client.get(base+'/case/rounds/1/materials').json()) == 8
    assert client.get(base+'/case/rounds/2/materials').status_code == 409
    assert client.get(base+'/learning/guide/project-context').status_code == 200


@pytest.mark.parametrize('option', ['M','Q'])
def test_campus_decision_changes_rounds_three_and_four_and_releases_selected_tests(local,option):
    client, _ = local
    project = create_campus(client)
    pid = project['id']
    from apps.api.main import ROOT
    from intentflow_core import teaching
    from intentflow_core.service import Service
    factory = sessionmaker(client.app.state.engine)
    with factory.begin() as session:
        row = session.get(Project,pid)
        row.details = {**row.details,'teaching_round':3}
        for number in (1,2):
            session.get(TeachingRound,(pid,number)).status = 'COMPLETED'
        session.get(TeachingRound,(pid,3)).status = 'ACTIVE'
        teaching.load_materials(Service(session,local[1],ROOT),pid,3)
    base = f'/api/projects/{pid}/case'
    options = client.get(base+'/decisions/options').json()
    assert [value['id'] for value in options['options']] == ['M','Q']
    item = options['materials'][0]
    response = client.post(base+'/decisions/preview',json={'option_id':option,
        'reason':'依据本轮报名数据，比较容量、安全顺位和人工确认的投入。','expected_basis':options['basis'],
        'evidence_refs':[{'id':item['id'],'version':item['version'],'line_from':1,'line_to':1}]})
    assert response.status_code == 201, response.text
    preview = response.json()
    assert preview['snapshot']['contracts']['4']['option_id'] == option
    response = client.post(f'{base}/decisions/{preview["preview_id"]}/apply',json={'confirmed':True,
        'expected_basis':options['basis'],'request_id':'select-campus-option'})
    assert response.status_code == 201, response.text
    repo = Path(project['repository'])
    assert commit(repo,'HEAD') != options['basis']['code_commit']
    assert (repo/'tests'/f'test_option_{option}.py').is_file()
    assert client.get(base).json()['contract']['option_id'] == option


@pytest.mark.parametrize('option', ['M','Q'])
def test_campus_runs_all_four_rounds_on_fixed_submissions_and_resolves_both_events(local,option):
    client, _ = local
    project = create_campus(client)
    pid = project['id']
    project_url = f'/api/projects/{pid}'
    base = project_url+'/case'
    event_url = project_url+'/teaching/events'
    for number in range(1,5):
        if number==3:
            options = client.get(base+'/decisions/options').json()
            material = options['materials'][0]
            decision = post(client,base+'/decisions/preview',{'option_id':option,
                'reason':'依据报名和候补材料，核对名额和被选队列的状态约束。','expected_basis':options['basis'],
                'evidence_refs':[{'id':material['id'],'version':material['version'],'line_from':1,'line_to':1}]},201)
            post(client,base+f'/decisions/{decision["preview_id"]}/apply',{
                'confirmed':True,'expected_basis':decision['basis'],'request_id':'campus-lifecycle-choice'},201)
        if number==4:
            catalog = client.get(event_url).json()
            assert len(catalog['definitions'])==2
            for event in catalog['definitions']:
                expected = client.get(event_url).json()['basis']
                instance = post(client,event_url+'/trigger',{'event_id':event['event_id'],
                    'definition_revision':event['revision'],'expected_basis':expected,'request_id':event['event_id']},201)
                if event['requires_contract_revision']:
                    url = event_url+f'/{instance["id"]}/contract-previews'
                    preview = post(client,url,{'expected_basis':expected},201)
                    post(client,url+f'/{preview["preview_id"]}/apply',{
                        'confirmed':True,'expected_basis':expected,'request_id':'campus-maintenance-change'},201)

        for step in ('project-context','problem-evidence'):
            review(client,pid,candidate(client,pid,step))
        draft = candidate(client,pid,'specification')
        post(client,base+'/requirement-draft',{'requirement_run_id':draft['id'],'output':draft['suggestion']})
        session = post(client,base+'/prototypes',{'requirement_run_id':draft['id']},201)
        actions = base+f'/prototypes/{session["id"]}'
        for expected in session['content']['steps']:
            result = post(client,actions+'/actions',{key:value for key,value in expected.items() if key!='accepted'})
            assert result['accepted']==expected['accepted'], result
        post(client,actions+'/findings',{'findings':'核对活动报名、名额限制和学生本人的操作边界，并记录了拒绝路径。'})
        review(client,pid,draft)
        review(client,pid,candidate(client,pid,'engineering-intent'))
        artifacts = client.get(project_url+'/artifacts').json()
        intent = next(row for row in reversed(artifacts) if row['kind']=='EngineeringIntent')
        change = post(client,project_url+'/changes',{'intent_id':intent['id']},201)
        preview = post(client,base+'/code/preview',{'mode':'reference'},201)
        applied = post(client,base+f'/code/{preview["id"]}/apply',{'confirmed':True})
        fixed = applied['content']['final_commit']
        post(client,base+f'/changes/{change["id"]}/finalize',{'confirmed':True,'final_commit':fixed})
        checked = post(client,project_url+f'/changes/{change["id"]}/verify',{
            'execute_tests':True,'final_commit':fixed})
        assert checked['data']['status']=='PASS', checked
        runtime = post(client,base+'/replay',{'confirmed':True})
        assert runtime['data']['after']['round']==number and runtime['data']['metrics']['persistence_ok']==1
        review(client,pid,candidate(client,pid,'runtime-outcome'))
        if number==4:
            state = client.get(event_url).json()
            assert len(state['required_checks'])==2 and not any(row['passed'] for row in state['required_checks'])
            for instance in (row for row in state['instances'] if not row['content']['successor_id']):
                url = event_url+'/'+instance['id']
                proof = post(client,url+'/replays',{'fixed_commit':fixed,'expected_basis':state['basis'],
                    'request_id':'campus-replay-'+instance['id']},201)
                assert proof['content']['status']=='SUCCEEDED', proof
                post(client,url+'/resolve',{'execution_id':proof['id'],'expected_basis':state['basis'],
                    'explanation':'按当前提交和维护合同重放验证，并核对角色权限、历史记录和保存恢复。',
                    'request_id':'campus-resolve-'+instance['id']})
        closed = post(client,base+'/rounds/close',{'confirmed':True,'expected_round':number,
            'summary':'本轮完成活动报名约定的变更，固定提交的验证和运行记录已保存，真实用户结果尚待观察。'})
        assert closed['rounds'][number-1]['status']=='COMPLETED'
        if number<4:
            post(client,base+'/rounds/start-next',{'confirmed':True,'expected_round':number})
