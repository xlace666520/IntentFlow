"""First 3.4 gate: claim-level evidence, immutable history and request idempotence."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.main import ROOT, create_app
from intentflow_core.models import EngineeringDraft, Project, TeachingRound
from intentflow_core.service import Service


STAGE = 'problem-evidence'
RAW_TEXT = '首行\r\n🛠 现场记录\r末行\n'


def project(client):
    result = client.post('/api/projects', json={'name': '证据协议验证', 'mode': 'blank'})
    assert result.status_code == 201
    return f'/api/projects/{result.json()["id"]}'


def evidence(client, base):
    result = client.post(base + '/evidence', json={
        'title': '访谈原文', 'type': 'Interview', 'content': RAW_TEXT,
    })
    assert result.status_code == 201
    return result.json()['id']


def submission(client, base, *, existing_material=False):
    source = None if existing_material else evidence(client, base)
    guide = client.get(f'{base}/learning/guide/{STAGE}').json()
    material = next(item for item in guide['materials'] if source is None or item['id'] == source)
    return {
        'request_id': 'request-2026-0001', 'expected_basis': guide['submission_basis'],
        'answers': {'attempt': '受访者记录了现场情况。', 'evidence': '使用第二行原文。', 'reflection': '下一步核对流程。'},
        'claims': [{'claim_id': 'c1', 'answer_field': 'attempt', 'text': '受访者在第二行记录了现场情况。'}],
        'citations': [{'citation_id': 'cit1', 'claim_id': 'c1', 'source_type': 'material', 'source_id': material['id'],
                       'source_version': material['version'], 'line_from': 2, 'line_to': 2, 'relation': 'SUPPORTS',
                       'reason': '第二行直接说明了受访者所记录的现场情况。'}],
    }


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_root=tmp_path)) as value:
        yield value


def test_lf_normalization_with_crlf_and_emoji(client):
    base = project(client)
    body = submission(client, base)
    path = f'{base}/learning/v2/submissions/{STAGE}'
    result = client.post(path, json=body)
    assert result.status_code == 201, result.text
    saved = result.json()
    citation = saved['content']['citations'][0]
    assert citation['excerpt'] == '🛠 现场记录'
    assert citation['claim_id'] == 'c1'
    assert citation['raw_sha256'] == hashlib.sha256(RAW_TEXT.encode()).hexdigest()
    assert citation['lf_sha256'] == hashlib.sha256('首行\n🛠 现场记录\n末行\n'.encode()).hexdigest()
    assert saved['content']['basis'] == body['expected_basis']


@pytest.mark.parametrize('invalid', [
    {'source_version': 'tampered'}, {'line_from': 3, 'line_to': 2}, {'line_to': 50},
    {'line_from': True}, {'claim_id': 'nonexistent'},
])
def test_invalid_citation_rejected_without_mutating_learning_note(client, invalid):
    base = project(client)
    body = submission(client, base)
    draft = {'revision': 0, 'content': {'attempt': '需要保留我的草稿。'}}
    note_path = f'{base}/learning/{STAGE}'
    saved = client.put(note_path, json=draft).json()
    body['citations'][0].update(invalid)
    path = f'{base}/learning/v2/submissions/{STAGE}'
    response = client.post(path, json=body)
    assert response.status_code == (422 if invalid.get('line_from') is True else 400)
    assert client.get(path).json()['items'] == []
    assert client.get(base + '/learning').json() == [saved]


def test_concurrent_idempotent_submission_cas(client):
    base = project(client)
    body = submission(client, base)
    path = f'{base}/learning/v2/submissions/{STAGE}'
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(lambda _: client.post(path, json=body), range(2)))
    assert sorted([first.status_code, second.status_code]) == [200, 201]
    assert first.json()['id'] == second.json()['id']
    changed = deepcopy(body)
    changed['claims'][0]['text'] = '此请求与已提交内容不同。'
    assert client.post(path, json=changed).status_code == 409
    assert len(client.get(path).json()['items']) == 1


def test_parent_submission_and_material_must_belong_to_current_project(client):
    base, other = project(client), project(client)
    body = submission(client, base)
    other_body = submission(client, other)
    path = f'{base}/learning/v2/submissions/{STAGE}'
    foreign = client.post(f'{other}/learning/v2/submissions/{STAGE}', json=other_body)
    assert foreign.status_code == 201
    assert client.post(path, json={**body, 'parent_submission_id': foreign.json()['id']}).status_code == 400
    assert client.post(path, json={**body, 'citations': other_body['citations']}).status_code == 400
    v1 = client.post(f'{base}/learning/submissions/{STAGE}', json=body['answers'])
    assert v1.status_code == 201
    assert v1.json()['kind'] == 'LEARNING_SUBMISSION'


def test_execution_citation_requires_confirmed_server_record_and_fixed_commit(client, tmp_path):
    base = project(client)
    pid = base.rsplit('/', 1)[1]
    body = submission(client, base)
    commit = '0123456789abcdef0123456789abcdef01234567'
    with Session(client.app.state.engine) as session, session.begin():
        service = Service(session, tmp_path, ROOT)
        verification = service.put(pid, 'Verification', '固定提交验证', {'final_commit': commit, 'status': 'PASS'},
                                   actor='deterministic-engine', workflow_step='verification').id
        observation = service.put(pid, 'RuntimeEvidence', '人工观察', {'code_commit': commit}).id
    fixed = {'citation_id': 'run1', 'claim_id': 'c1', 'source_type': 'execution', 'source_id': verification,
             'code_commit': commit[:8], 'relation': 'SUPPORTS', 'reason': '该固定版本的执行记录支持这项工程判断。'}
    path = f'{base}/learning/v2/submissions/{STAGE}'
    assert client.post(path, json={**body, 'citations': [{**fixed, 'code_commit': '76543210'}]}).status_code == 400
    assert client.post(path, json={**body, 'citations': [{**fixed, 'source_id': observation}]}).status_code == 400
    saved = client.post(path, json={**body, 'citations': [*body['citations'], fixed]})
    assert saved.status_code == 201, saved.text
    assert saved.json()['content']['citations'][1]['code_commit'] == commit
    assert saved.json()['content']['citations'][1]['execution_kind'] == 'Verification'
    with Session(client.app.state.engine) as session:
        item = session.get(EngineeringDraft, saved.json()['id'])
        session.delete(item)
        with pytest.raises(ValueError, match='不能覆盖历史'):
            session.flush()


def test_frozen_case_round_rejects_new_submission_and_preserves_history(client):
    result = client.post('/api/projects', json={'name': '冻结边界', 'mode': 'property'})
    assert result.status_code == 201
    pid = result.json()['id']
    base = f'/api/projects/{pid}'
    body = submission(client, base, existing_material=True)
    path = f'{base}/learning/v2/submissions/{STAGE}'
    saved = client.post(path, json=body)
    assert saved.status_code == 201, saved.text
    with Session(client.app.state.engine) as session, session.begin():
        round_ = session.get(TeachingRound, (pid, 1))
        round_.status = 'COMPLETED'
        project_row = session.get(Project, pid)
        project_row.details = {**project_row.details, 'teaching_round_status': 'COMPLETED'}
    assert client.post(path, json=body).status_code == 200
    assert client.post(path, json={**body, 'request_id': 'new-frozen-request'}).status_code == 409
    assert len(client.get(path).json()['items']) == 1
    assert client.get(path + '?round_no=2').status_code == 400
