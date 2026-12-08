"""Fixed commits, repeatable traces and isolated recovery."""
from adapters.git import commit, git
from apps.api.main import ROOT
from intentflow_core.models import EngineeringDraft
from intentflow_core.service import Service
from tests.v20.test_decision_options import decision_case
from tests.v20.test_property_rounds import implement_fixture
from tests.v35.test_event_triggers_and_contracts import move_to_round_four, path, trigger


def install_case_code(repo):
    for number in range(1,5):
        implement_fixture(repo,number)
    git(repo,'add','--','.')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','验证用第四轮代码')
    return commit(repo,'HEAD')


def prepare_round4(decision_case):
    client,pid,repo,factory = move_to_round_four(decision_case, 'A')
    fixed = install_case_code(repo)
    with factory.begin() as session:
        service = Service(session,decision_case[3],ROOT)
        upstream = []
        for kind in ('Context', 'Problem', 'Specification', 'EngineeringIntent'):
            item = service.put(pid,kind,'回归夹具材料',{},upstream)
            upstream = [item.id]
        service.put(pid,'ChangeRecord','登记当前固定提交',{'final_commit':fixed,'implementation_submitted':True},
                    upstream, workflow_step='software-change')
    instance = trigger(client,pid,'EVT-A-ERR-02').json()
    current = client.get(path(pid)).json()['basis']
    return client,pid,repo,instance,fixed,current


def test_same_commit_clock_and_seed_produce_same_normalized_hash_and_preserve_corrupt_file(decision_case):
    client,pid,repo,instance,fixed,basis = prepare_round4(decision_case)
    endpoint = f'{path(pid)}/{instance["id"]}/replays'
    marker = repo/'student_work.txt'
    marker.write_text('未提交的学生内容',encoding='utf-8')
    results = [client.post(endpoint,json={'fixed_commit':fixed,'request_id':f'stable-replay-{i}','expected_basis':basis})
               for i in range(2)]
    assert all(result.status_code==201 for result in results), [result.text for result in results]
    left,right = (result.json() for result in results)
    assert left['id'] != right['id']
    assert left['content']['status'] == right['content']['status'] == 'SUCCEEDED'
    assert left['content']['normalized_state'] == right['content']['normalized_state']
    assert left['content']['output_hash'] == right['content']['output_hash']
    assert left['content']['corrupt_file_preserved'] is True
    assert marker.read_text(encoding='utf-8') == '未提交的学生内容'
    assert git(repo,'status','--porcelain').strip() == '?? student_work.txt'


def test_interrupted_replay_recovery_appends_terminal_record(decision_case):
    from intentflow_core import teaching_event_replay
    client,pid,_,instance,fixed,basis = prepare_round4(decision_case)
    factory = decision_case[2]
    with factory.begin() as session:
        service = Service(session,decision_case[3],ROOT)
        queued, created = teaching_event_replay.prepare(service,pid,instance['id'],fixed,basis,'interrupted-run',False)
        assert created is True and queued['status'] == 'RUNNING'
    with factory.begin() as session:
        teaching_event_replay.recover_interrupted(session)
    with factory() as session:
        result=session.get(EngineeringDraft,queued['id'])
        assert result.kind == 'TEACHING_EVENT_EXECUTION'
        assert result.content['status'] == 'INTERRUPTED'


def test_historical_diagnostic_replays_original_strict_contract(decision_case):
    from shutil import copyfile
    client,pid,repo,_ = move_to_round_four(decision_case,'C')
    install_case_code(repo)
    for file in (ROOT/'intentflow_core/reference_solutions/option-C/round-04').glob('*.py'):
        copyfile(file,repo/file.name)
    git(repo,'add','--','.')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','旧严格端点参考实现')
    fixed=commit(repo,'HEAD')
    event_path=path(pid)
    instance=trigger(client,pid).json()
    old_basis=client.get(event_path).json()['basis']
    prefix=f'{event_path}/{instance["id"]}/contract-previews'
    selected=client.post(prefix,json={'expected_basis':old_basis}).json()
    assert client.post(f'{prefix}/{selected["preview_id"]}/apply',json={'expected_basis':old_basis,
        'request_id':'apply-for-history','confirmed':True}).status_code == 201
    new_basis=client.get(event_path).json()['basis']
    result=client.post(f'{event_path}/{instance["id"]}/replays',json={'expected_basis':new_basis,
                      'historical':True,'request_id':'replay-old-strict','fixed_commit':fixed})
    assert result.status_code == 201, result.text
    replay=result.json()['content']
    assert replay['status'] == 'SUCCEEDED'
    assert replay['mode'] == 'historical_diagnostic'
    assert replay['contract_hash'] == old_basis['contract_hash'] != new_basis['contract_hash']
    rejected=client.post(f'{event_path}/{instance["id"]}/resolve',json={'expected_basis':new_basis,
        'execution_id':result.json()['id'],'request_id':'reject-historical-resolution',
        'explanation':'这次重放固定在原始严格合同，历史诊断仅用于核对旧版本的行为。'})
    assert rejected.status_code == 400, rejected.text
