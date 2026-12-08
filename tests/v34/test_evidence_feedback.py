"""Specification examples and unseen counterexamples for bounded feedback."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.main import ROOT, create_app
from intentflow_core.case_materials import catalog
from intentflow_core.evidence_feedback import evaluate_claim
from intentflow_core.models import Project, TeachingRound
from intentflow_core import teaching
from intentflow_core.service import Service
from tests.v20.test_decision_options import decision_case, preview
from tests.v20.test_decision_apply_recovery import apply
from tests.v34.test_evidence_protocol import client, project, submission


FIXTURES = Path(__file__).parent / 'fixtures'


def rows(name):
    return [json.loads(line) for line in (FIXTURES / f'{name}.jsonl').read_text(encoding='utf-8').splitlines()]


def originals():
    result = {row['id']: row for row in catalog(ROOT)}
    decision = 'decisions/choice-cards.md'
    path = ROOT / 'examples/property-management/case-materials' / decision
    result['property-decision-choice-cards'] = {'version':'property-decisions-1', 'file':decision,
                                                 'content':path.read_text(encoding='utf-8')}
    return result


def citations(row):
    materials = originals()
    return [dict(ref, material_id=ref['source_id'], origin='case-materials/' + materials[ref['source_id']]['file'],
                 lf_sha256=hashlib.sha256(materials[ref['source_id']]['content'].encode()).hexdigest())
            for ref in row['citations']]


def test_author_and_heldout_sets_have_72_distinct_cases_and_valid_material_lines():
    author, heldout = rows('author-labels'), rows('heldout')
    assert (len(author), len(heldout)) == (48, 24)
    assert len({row['case_id'] for row in author + heldout}) == 72
    assert len({row['claim']['text'] for row in author + heldout}) == 72
    materials = originals()
    for row in author + heldout:
        for ref in row['citations']:
            material = materials[ref['source_id']]
            assert material['version'] == ref['source_version'], row['case_id']
            assert 1 <= ref['line_from'] <= ref['line_to'] <= len(material['content'].split('\n')), row['case_id']


@pytest.mark.parametrize('row', rows('author-labels'), ids=lambda row: row['case_id'])
def test_all_48_author_labels_match_expected_verdict_and_criterion(row):
    feedback = evaluate_claim(row['claim'], citations(row), ROOT)
    assert feedback['verdict'] == row['expected_verdict']
    assert feedback['criterion_id'] == row['expected_criterion_id']


@pytest.mark.parametrize('row', rows('heldout'), ids=lambda row: row['case_id'])
def test_all_24_heldout_counterexamples_match_expected_verdict(row):
    feedback = evaluate_claim(row['claim'], citations(row), ROOT)
    assert feedback['verdict'] == row['expected_verdict']
    assert feedback['verdict'] != row['forbidden_verdict']


def test_reversed_relation_and_keyword_stuffing():
    row = rows('author-labels')[0]
    changed = citations(row)
    changed[1]['relation'] = 'SUPPORTS'
    reversed_feedback = evaluate_claim(row['claim'], changed, ROOT)
    assert reversed_feedback['verdict'] == 'CONFLICTED'
    assert reversed_feedback['criterion_id'].endswith(':REVERSED_RELATION')
    claim = {**row['claim'], 'conditions': []}
    assert evaluate_claim(claim, citations(row), ROOT)['verdict'] == 'INSUFFICIENT'
    substituted = deepcopy(citations(row))
    substituted[0]['lf_sha256'] = '0' * 64
    assert evaluate_claim(row['claim'], substituted, ROOT)['verdict'] != 'SUPPORTED'


def test_unknown_topic_requests_human_review_and_catalog_contains_no_private_rule_data(client):
    base = project(client)
    body = submission(client, base)
    body['claims'][0].update(topic_id='unknown-topic', topic_schema_version='property-topics-1.0')
    path = f'{base}/learning/v2/submissions/problem-evidence'
    response = client.post(path, json=body)
    assert response.status_code == 201, response.text
    saved = response.json()
    feedback = client.get(f'{base}/learning/v2/submissions/{saved["id"]}/feedback').json()['items'][0]
    assert feedback['content']['items'][0]['verdict'] == 'REVIEW_REQUIRED'
    catalog_response = client.get(base + '/learning/v2/topics')
    assert catalog_response.status_code == 200
    for marker in ('trusted_material_facts','expected_predicates','HO-T01-01','overclaim_guards'):
        assert marker not in catalog_response.text


@pytest.mark.parametrize('failure', ['timeout', 'rate-limit', 'html', 'null-content', 'structured-content'])
def test_model_failure_preserves_submission_and_feedback_without_holding_sqlite_write_lock(tmp_path, failure):
    db = tmp_path / 'intentflow.db'
    calls = []

    def respond(request):
        with sqlite3.connect(db, timeout=0) as database:
            database.execute('BEGIN IMMEDIATE')
            counts = dict(database.execute('SELECT kind, count(*) FROM engineering_drafts GROUP BY kind'))
            assert counts['LEARNING_SUBMISSION_V2'] == 1 and counts['LEARNING_FEEDBACK'] == 1
        calls.append(json.loads(request.content))
        if failure == 'timeout':
            raise httpx.ReadTimeout('内部请求详情', request=request)
        if failure == 'rate-limit':
            return httpx.Response(429, json={'error':'internal-quota'})
        if failure in {'null-content', 'structured-content'}:
            content = None if failure == 'null-content' else [{'text': '未采用的结构内容'}]
            return httpx.Response(200, json={'choices':[{'message':{'content':content}}]})
        return httpx.Response(502, text='<html>internal-nginx</html>')

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        with TestClient(create_app(data_root=tmp_path, provider_client=transport)) as api:
            p = api.post('/api/projects', json={'name':'模型事务边界', 'ai_enabled': True, 'api_key':'local-test-key'})
            assert p.status_code == 201
            base = f'/api/projects/{p.json()["id"]}'
            body = submission(api, base)
            result = api.post(f'{base}/learning/v2/submissions/problem-evidence', json=body)
            assert result.status_code == 201
            assert len(calls) == 1
            assert result.json()['feedback']['content']['status'] == 'PARTIAL_MODEL_FAILED'
            assert result.json()['feedback']['content']['items'][0]['verdict'] == 'REVIEW_REQUIRED'
            for private in ('internal-nginx', 'internal-quota', '内部请求详情', 'trusted_material_facts', 'HO-T01-01'):
                assert private not in result.text + json.dumps(calls, ensure_ascii=False)


def test_feedback_retry_uses_original_submission_and_serializes_frozen_attempts(client):
    p = client.post('/api/projects', json={'name':'重试反馈', 'mode':'property'}).json()
    base = f'/api/projects/{p["id"]}'
    original = submission(client, base, existing_material=True)
    saved = client.post(f'{base}/learning/v2/submissions/problem-evidence', json=original).json()
    client.put(base + '/learning/problem-evidence', json={'revision':0, 'content':{'attempt':'新草稿，不用于旧反馈。'}})
    with Session(client.app.state.engine) as session, session.begin():
        frozen = session.get(TeachingRound, (p['id'], 1))
        frozen.status = 'COMPLETED'
        frozen.snapshot = {'marker': '课程回合成果'}

    path = f'{base}/learning/v2/submissions/{saved["id"]}/feedback-retries'
    payload = {'expected_feedback_attempt':1}
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda n: client.post(path, json={**payload, 'request_id':f'retry-test-{n}'}), range(2)))
    assert sorted(response.status_code for response in responses) == [201, 409]
    retried = next(response.json() for response in responses if response.status_code == 201)
    assert retried['content']['is_post_freeze_supplement'] is True
    assert retried['content']['items'] == saved['feedback']['content']['items']
    duplicate = client.post(path, json={**payload, 'request_id':retried['content']['request_id']})
    assert duplicate.status_code == 200 and duplicate.json()['id'] == retried['id']
    replay = client.post(f'{base}/learning/v2/submissions/problem-evidence', json=original)
    assert replay.status_code == 200 and replay.json()['feedback']['id'] == saved['feedback']['id']
    with Session(client.app.state.engine) as session:
        assert session.get(TeachingRound, (p['id'], 1)).snapshot == {'marker':'课程回合成果'}


def test_appropriate_material_spans_must_be_bound_to_their_conditions():
    row = deepcopy(rows('author-labels')[8])
    for condition in row['claim']['conditions']:
        condition['citation_ids'] = ['cit1']
    result = evaluate_claim(row['claim'], citations(row), ROOT)
    assert result['verdict'] == 'INSUFFICIENT'


def test_eligible_fixed_execution_evidence_does_not_replace_material_controls():
    row = rows('author-labels')[36]
    evidence = {'citation_id':'exec1', 'claim_id':row['claim']['claim_id'], 'source_type':'execution',
                'execution_kind':'Verification','code_commit':'f'*40,'relation':'SUPPORTS'}
    result = evaluate_claim(row['claim'], [evidence], ROOT)
    assert result['verdict'] == 'INSUFFICIENT'
    assert result['criterion_id'].endswith(':MISSING_COUNTER_EVIDENCE')
    assert result['source_refs'] == ['exec1']


def test_explicit_limitation_is_not_misread_as_an_overclaim():
    row = rows('author-labels')[4]
    claim = {**row['claim'], 'text':'这批模拟样本不能证明真实小区投诉率下降。'}
    assert evaluate_claim(claim, citations(row), ROOT)['verdict'] == 'SUPPORTED'


def test_topic_directory_matches_the_rounds_with_relevant_materials(client):
    project_row = client.post('/api/projects', json={'name':'轮次主题', 'mode':'property'}).json()
    topics = client.get(f'/api/projects/{project_row["id"]}/learning/v2/topics').json()['topics']
    ids = {topic['topic_id'] for topic in topics}
    assert {'T05_ROLE_PERMISSION_BOUNDARY', 'T10_TEST_COVERAGE_SCOPE'} <= ids
    assert not {'T01_FACT_VS_HYPOTHESIS', 'T02_SIMULATED_SOURCE_BOUNDARY', 'T11_PERSISTENCE_RECOVERY_ROUNDTRIP'} & ids


def test_round4_feedback_uses_real_released_choice_card_and_maintenance_material(decision_case):
    api, project_row, factory, data = decision_case
    pid = project_row['id']
    apply(api, pid, preview(api, pid, 'B').json(), key='round-four-b')
    with factory.begin() as session:
        project = session.get(Project, pid)
        project.details = {**project.details, 'teaching_round': 4}
        session.get(TeachingRound, (pid, 3)).status = 'COMPLETED'
        session.get(TeachingRound, (pid, 4)).status = 'ACTIVE'
        teaching.load_materials(Service(session, data, ROOT), pid, 4)
    base = f'/api/projects/{pid}'
    guide = api.get(base+'/learning/guide/problem-evidence').json()
    available = {item['material_id']: item['id'] for item in guide['materials']}
    example = rows('author-labels')[28]
    refs = [{**citation, 'source_id': available['property-decision-cards-1'
            if citation['source_id'] == 'property-decision-choice-cards' else citation['source_id']]}
            for citation in example['citations']]
    payload = {'request_id':'real-case-material', 'expected_basis':guide['submission_basis'],
               'answers':{'attempt':'以第四轮材料审视改约历史。', 'reflection':'用恢复结果核对。'},
               'claims':[example['claim']], 'citations':refs}
    result = api.post(base+'/learning/v2/submissions/problem-evidence', json=payload)
    assert result.status_code == 201, result.text
    assert result.json()['feedback']['content']['items'][0]['verdict'] == 'SUPPORTED'
