"""Reading and notebook contracts for the three reported UI problems."""
from copy import deepcopy
import pytest
from intentflow_core.case_contracts import guide, STAGES, definition
from test_property_case import client, project

@pytest.mark.parametrize('number',[1,2,3,4])
@pytest.mark.parametrize('stage',STAGES)
def test_all_notebooks_keep_round_scope_and_stage_specific_answer_guidance(number,stage):
    lesson=guide(number,stage,[])['notebook']
    assert [q['id'] for q in lesson['sections']]==['attempt','evidence','reflection']
    assert all(len(q['steps'])==3 and q['question'] and q['placeholder'] for q in lesson['sections'])
    assert all(word in lesson['sample']['attempt'] for word in definition(number)['focus'])
    assert len(lesson['self_checks'])==3
    assert all(check['id'].startswith(f'r{number}:{stage}:') and check['help'] for check in lesson['self_checks'])
    # A generic original-case sample must not masquerade as all 32 answers.
    other=guide(number,'verification' if stage!='verification' else 'problem-evidence',[])['notebook']
    assert other['sections'][0]['steps']!=lesson['sections'][0]['steps']
    assert other['sample']!=lesson['sample']
    assert '不代表验收结果' in lesson['sample_notice']
    if number==1:assert '上一轮' not in str(lesson['sections'])

def test_notebook_draft_keeps_citations_and_explicit_removal_without_changing_formal_outputs(client):
    p=project(client);base=f'/api/projects/{p["id"]}';g=client.get(base+'/learning/guide/project-context').json()
    m=g['materials'][0];check=g['notebook']['self_checks'][0]['id']
    original=client.get(base+'/artifacts').json()
    citation={'id':m['id'],'version':m['version'],'line_from':5,'line_to':5,'relation':'SUPPORTS','reason':'该位置用于说明本轮范围与自己的判断之间的支持关系。'}
    content={'attempt':'独立填写的判断','evidence':'自己的证据说明','reflection':'尚需验证','checked':[check],'citations':[citation]}
    assert client.put(base+'/learning/project-context',json={'revision':0,'content':content}).status_code==200
    restored=client.get(base+'/learning').json()[0]
    assert restored['content']==content
    cleared={**content,'citations':[]}
    assert client.put(base+'/learning/project-context',json={'revision':1,'content':cleared}).status_code==200
    assert client.get(base+'/learning').json()[0]['content']['citations']==[]
    assert client.get(base+'/artifacts').json()==original

def test_server_submission_keeps_self_checks_and_history_without_accepting_client_score(client):
    p=project(client);base=f'/api/projects/{p["id"]}/learning';g=client.get(base+'/guide/project-context').json()
    body={'attempt':'本轮提交和人工派单形成核心闭环，依据本轮任务书说明继承能力与当前新增范围。','evidence':'材料中的可核对条款。','reflection':'需要对照自己的测试和实际运行验证，不能根据参考样例声称已通过。','checked':[g['notebook']['self_checks'][0]['id']],'citations':[]}
    first=client.post(base+'/submissions/project-context',json=body).json()
    assert first['content']['answers']['checked']==body['checked']
    edited=deepcopy(body);edited['reflection']+='还需要补充越权拒绝的实际检查。'
    second=client.post(base+'/submissions/project-context',json=edited).json()
    assert second['content']['feedback']['comparison']['changed_fields']==['reflection']
    assert client.get(base+'/submissions/project-context').json()[0]==first
    assert client.post(base+'/submissions/project-context',json={**body,'score':100}).status_code==422
