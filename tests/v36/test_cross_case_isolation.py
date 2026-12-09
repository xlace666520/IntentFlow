"""Case aliases and material identities never cross project boundaries."""
from sqlalchemy.orm import Session

from apps.api.main import ROOT
from intentflow_core.service import Service
from tests.v34.test_evidence_protocol import STAGE, submission
from tests.v36.test_case_packages_and_sandbox import local
from tests.v36.test_campus_four_rounds import create_campus


def test_campus_and_property_cannot_use_each_others_routes_or_evidence(local):
    client, data = local
    campus = create_campus(client)
    property_project = client.post('/api/projects', json={'name': '独立物业项目', 'mode': 'property'}).json()
    campus_base = f'/api/projects/{campus["id"]}'
    property_base = f'/api/projects/{property_project["id"]}'
    assert client.get(campus_base + '/property').status_code == 400
    assert client.get(campus_base + '/case').json()['case']['case_id'] == 'campus-enrollment'
    assert client.get(property_base + '/case').json()['case']['case_id'] == 'property-management'

    suffix = f'/learning/v2/submissions/{STAGE}'
    property_answer = submission(client, property_base, existing_material=True)
    campus_answer = submission(client, campus_base, existing_material=True)
    foreign_material_id = property_answer['citations'][0]['source_id']
    campus_materials = client.get(campus_base + '/case/rounds/1/materials').json()
    assert foreign_material_id not in {row['id'] for row in campus_materials}

    commit = '0123456789abcdef0123456789abcdef01234567'
    with Session(client.app.state.engine) as session, session.begin():
        service = Service(session, data, ROOT)
        sources = []
        for kind in ('Context', 'Problem', 'Specification', 'EngineeringIntent', 'ChangeRecord'):
            record = service.put(property_project['id'], kind, kind, {}, sources=sources)
            sources = [record.id]
        verification = service.put(
            property_project['id'], 'Verification', '物业固定提交验证',
            {'final_commit': commit, 'status': 'PASS'},
            sources=sources, actor='deterministic-engine', workflow_step='verification',
        ).id
    execution = {
        'citation_id': 'run1', 'claim_id': 'c1', 'source_type': 'execution',
        'source_id': verification, 'code_commit': commit, 'relation': 'SUPPORTS',
        'reason': '该固定版本的执行记录支持这项工程判断。',
    }
    property_answer['citations'].append(execution)
    saved = client.post(property_base + suffix, json=property_answer)
    assert saved.status_code == 201, saved.text

    for foreign in (
        {'citations': [property_answer['citations'][0]]},
        {'citations': [execution]},
        {'parent_submission_id': saved.json()['id']},
    ):
        response = client.post(campus_base + suffix, json={**campus_answer, **foreign})
        assert response.status_code == 400, response.text
    assert client.get(campus_base + suffix).json()['items'] == []
    assert client.post(campus_base + suffix, json=campus_answer).status_code == 201
