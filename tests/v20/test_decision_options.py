"""Finite choices bind actual project, resource and code versions."""
from pathlib import Path
import pytest
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from apps.api.main import create_app, ROOT
from intentflow_core.models import Project, TeachingRound
from intentflow_core import teaching
from intentflow_core.service import Service
from adapters.git import git, commit


@pytest.fixture
def decision_case(tmp_path):
    app = create_app(data_root=tmp_path/'data')
    with TestClient(app) as client:
        p = client.post('/api/projects', json={'name':'方案隔离夹具','mode':'property'}).json()
        factory = sessionmaker(app.state.engine, expire_on_commit=False)
        with factory.begin() as session:
            project = session.get(Project,p['id'])
            project.details = {**project.details,'teaching_round':3,'decision_workflow':'finite-1'}
            for n in (1,2): session.get(TeachingRound,(p['id'],n)).status='COMPLETED'
            session.get(TeachingRound,(p['id'],3)).status='ACTIVE'
            svc=Service(session,tmp_path/'data',ROOT)
            teaching.load_materials(svc,p['id'],3)
        yield client,p,factory,tmp_path/'data'
    app.state.engine.dispose()


def preview(client,pid,option='B',basis=None):
    base=f'/api/projects/{pid}/property/decisions'
    options=client.get(base+'/options').json()
    ref=options['materials'][0]
    return client.post(base+'/preview',json={'option_id':option,'reason':'材料显示时间修改需要保留前后约定及原因，选择对应方案进行验证。',
        'evidence_refs':[{'id':ref['id'],'version':ref['version'],'line_from':5,'line_to':5}],
        'expected_basis':basis or options['basis']})


def test_options_are_round_gated_and_query_is_read_only(decision_case):
    c,p,factory,_=decision_case
    base=f"/api/projects/{p['id']}/property/decisions/options"
    before=commit(p['repository'],'HEAD')
    response=c.get(base)
    assert response.status_code==200,response.text
    assert [o['id'] for o in response.json()['options']]==['A','B','C']
    assert commit(p['repository'],'HEAD')==before
    assert not git(p['repository'],'status','--porcelain').strip()
    for number in (1,2,4):
        with factory.begin() as s:
            project=s.get(Project,p['id']);project.details={**project.details,'teaching_round':number}
        assert c.get(base).status_code==409
    assert c.get('/api/projects/missing/property/decisions/options').status_code in (400,404)


def test_preview_changes_tasks_without_publishing_or_changing_basis(decision_case):
    c,p,_,_=decision_case
    before=commit(p['repository'],'HEAD')
    previews=[]
    for option in ('A','B','C'):
        r=preview(c,p['id'],option)
        assert r.status_code==201,r.text
        previews.append(r.json())
    assert len({v['contract_hash'] for v in previews})==3
    assert '改约' in str(previews[1]['contract'])
    assert '逾期' in str(previews[2]['contract'])
    assert all(v['basis']==previews[0]['basis'] for v in previews)
    assert commit(p['repository'],'HEAD')==before
    assert not (Path(p['repository'])/'tests/test_option_B.py').exists()


def test_preview_rejects_stale_basis_and_invalid_evidence(decision_case):
    c,p,_,_=decision_case
    base=f"/api/projects/{p['id']}/property/decisions"
    r=c.get(base+'/options')
    assert r.status_code==200,r.text
    basis={**r.json()['basis'],'code_commit':'0'*40}
    assert preview(c,p['id'],basis=basis).status_code==409
    ref=r.json()['materials'][0]
    payload={'option_id':'C','reason':'需要检查逾期工单并留下明确的材料依据。','expected_basis':r.json()['basis'],
        'evidence_refs':[{'id':ref['id'],'version':ref['version'],'line_from':999999,'line_to':999999}]}
    assert c.post(base+'/preview',json=payload).status_code==400
    payload['option_id']='arbitrary-command'
    assert c.post(base+'/preview',json=payload).status_code in (400,422)
