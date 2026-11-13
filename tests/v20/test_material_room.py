"""Catalog integrity and direct API isolation; no learner results are inferred."""
from pathlib import Path
import hashlib
import json
import pytest
from fastapi.testclient import TestClient
from apps.api.main import create_app,ROOT
from intentflow_core.models import TeachingRound
from intentflow_core.service import Service
from intentflow_core import teaching
from intentflow_core.case_materials import catalog,reference
from intentflow_core.workflow.input_builder import build


def test_all_materials_have_distinct_identity_and_source():
    rows=list(catalog(ROOT))
    assert len(rows)==33
    assert [sum(x['round']==n for x in rows) for n in range(1,5)]==[8,8,9,8]
    assert len({x['id'] for x in rows})==33
    assert {x['evidence_kind'] for x in rows}=={'约定','虚构场景','任务模板','模拟数据'}


def test_locked_materials_denied_and_context_uses_current_round(tmp_path):
    app=create_app(data_root=tmp_path/'data')
    try:
        with TestClient(app) as client:
            pid=client.post('/api/projects',json={'name':'资料室夹具'}).json()['id']
            factory=app.state.execution_manager.factory
            with factory.begin() as session:
                svc=Service(session,tmp_path/'data',ROOT);p=svc.project(pid)
                p.details={**p.details,'teaching_mode':True,'teaching_round':1}
                teaching.initialize(svc,pid)
            assert client.get(f'/api/projects/{pid}/teaching/materials/2').status_code==409
            values=client.get(f'/api/projects/{pid}/teaching/materials/1').json()
            assert len(values)==8
            for value in values:
                d=value['data'];assert hashlib.sha256(d['content'].encode()).hexdigest()==d['material_hash']
            with factory.begin() as session:
                svc=Service(session,tmp_path/'data',ROOT);p=svc.project(pid)
                session.get(TeachingRound,(pid,1)).status='COMPLETED'
                session.get(TeachingRound,(pid,2)).status='ACTIVE'
                p.details={**p.details,'teaching_round':2};session.flush()
                teaching.load_materials(svc,pid,2);teaching.load_materials(svc,pid,2)
                sources=build(svc,pid,'project-context',include_context=False)['sources']
                assert len(sources)==8 and all(x['data']['teaching_round']==2 for x in sources)
            assert len(client.get(f'/api/projects/{pid}/teaching/materials/1').json())==8
            assert len(client.get(f'/api/projects/{pid}/teaching/materials/2').json())==8
    finally:app.state.engine.dispose()


@pytest.mark.parametrize('change',[{'file':'../outside.md'},{'round':5},{'source_label':''},{'evidence_kind':''}])
def test_invalid_catalog_rejected(tmp_path,change):
    base=tmp_path/'examples/property-management/case-materials';(base/'round-01').mkdir(parents=True)
    (base/'round-01/a.md').write_text('教学来源')
    row={'id':'a','round':1,'file':'round-01/a.md','version':'1','source_label':'约定','evidence_kind':'约定',**change}
    (base/'catalog.json').write_text(json.dumps([row]))
    with pytest.raises(ValueError):list(catalog(tmp_path))
