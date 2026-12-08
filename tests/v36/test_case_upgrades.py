"""Static case upgrades preserve completed round materials and roll back atomically."""
from copy import deepcopy
import json

from sqlalchemy.orm import sessionmaker

from apps.api.main import ROOT
from intentflow_core.models import Project, TeachingRound
from tests.v36.test_case_packages_and_sandbox import apply, local, package, validate


def property_package():
    rows = json.loads((ROOT/'examples/property-management/case-materials/catalog.json').read_text(encoding='utf-8'))
    files = {f'case-materials/{row["file"]}':
             (ROOT/'examples/property-management/case-materials'/row['file']).read_bytes() for row in rows}
    active = next(row for row in rows if row['round'] == 2)
    active['version'] = 'property-materials-2.0'
    files[f'case-materials/{active["file"]}'] += '\n适配器升级后的第二轮补充材料。\n'.encode()
    files['case-materials/catalog.json'] = json.dumps(rows, ensure_ascii=False).encode()
    return package(entries=files, case_id='property-management', adapter_id='property-management',
                   case_version='property-contract-3.1', decision_options=['A','B','C'])


def test_case_upgrade_preview_retains_frozen_rounds_and_failed_apply_rolls_back(local, monkeypatch):
    from intentflow_core import case_upgrades

    client, _ = local
    raw = property_package()
    assert apply(client,raw,validate(client,raw).json()['validation_hash']).status_code == 201
    created = client.post('/api/projects',json={'name':'升级副本','mode':'property'}).json()
    pid = created['id']
    factory = sessionmaker(client.app.state.engine)
    with factory.begin() as session:
        project = session.get(Project,pid)
        project.details = {**project.details,'fork_origin':{'project_id':'original'},'teaching_round':2}
        first = session.get(TeachingRound,(pid,1))
        first.status = 'COMPLETED'
        first.snapshot = {'retained':'historic-first'}
        session.get(TeachingRound,(pid,2)).status = 'ACTIVE'
        original = deepcopy(project.details)
    base = f'/api/projects/{pid}'
    frozen = client.get(base+'/case/rounds/1/materials').json()
    preview = client.post(base+'/case-upgrades/preview',json={'case_version':'property-contract-3.1'})
    assert preview.status_code == 201, preview.text
    candidate = preview.json()
    endpoint = base+'/case-upgrades/'+candidate['preview_id']+'/apply'
    body = {'expected_basis':candidate['basis'],'confirmed':True,'request_id':'property-upgrade-version'}
    with monkeypatch.context() as patch:
        def fail(*args):
            raise ValueError('模拟应用过程失败')
        patch.setattr(case_upgrades, 'load_bound_materials', fail)
        failed = client.post(endpoint,json=body)
        assert failed.status_code == 400 and '模拟' in failed.text
    with factory.begin() as session:
        assert session.get(Project,pid).details == original
        assert session.get(TeachingRound,(pid,1)).snapshot == {'retained':'historic-first'}
    updated = client.post(endpoint,json=body)
    assert updated.status_code == 200, updated.text
    assert client.post(endpoint,json=body).json() == updated.json()
    assert client.get(base+'/case/rounds/1/materials').json() == frozen
    active = client.get(base+'/case/rounds/2/materials').json()
    assert any('升级后的第二轮' in row['data']['content'] for row in active)
