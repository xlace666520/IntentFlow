"""Comparable rule evidence, source changes and immutable sample examples."""
from copy import deepcopy

from intentflow_core.learning_comparison import compare_records
from tests.v34.test_evidence_protocol import client, project, submission


STAGE = 'problem-evidence'


def revisions(client, base):
    body = submission(client, base)
    url = f'{base}/learning/v2/submissions/{STAGE}'
    old = client.post(url, json=body)
    assert old.status_code == 201
    body['request_id'] = 'revision-request-id'
    body['parent_submission_id'] = old.json()['id']
    body['claims'][0]['text'] = '这处现场记录支持进一步调查。'
    body['citations'][0]['reason'] = '第二行说明了现场记录并支持进一步调查。'
    body['citations'][0]['line_to'] = 3
    new = client.post(url, json=body)
    assert new.status_code == 201
    return old.json(), new.json()


def test_same_ruleset_and_basis_comparison_tracks_claim_citation_and_verdict_diffs(client):
    base = project(client)
    left, right = revisions(client, base)
    response = client.get(f'{base}/learning/v2/comparisons', params={'left_id':left['id'], 'right_id':right['id']})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['comparable'] is True
    assert [change['id'] for change in result['changed_claims']] == ['c1']
    assert [change['id'] for change in result['changed_citations']] == ['cit1']
    assert [change['id'] for change in result['changed_reasons']] == ['cit1']
    assert result['changed_verdicts'] == []


def test_different_ruleset_or_contract_disables_comparison_and_identifies_fixed_commit_change(client):
    left, right = revisions(client, project(client))
    alternate = deepcopy(right)
    alternate['feedback']['content']['ruleset_hash'] = 'different'
    alternate['content']['basis']['contract_hash'] = 'new-contract'
    alternate['content']['citations'].append({'citation_id':'ex1','claim_id':'c1','source_type':'execution',
        'source_id':'test-run','code_commit':'f'*40,'relation':'SUPPORTS','reason':'固定提交记录提供了可核对的执行证据。'})
    result = compare_records(left, alternate)
    assert result['comparable'] is False
    assert set(result['incomparable_reasons']) == {'ruleset_hash','contract_hash'}
    assert result['changed_verdicts'] is None
    assert result['basis_diff']['code_commits'] == {'left': [], 'right': ['f'*40]}


def test_legacy_feedback_and_draft_with_missing_citation_remain_readable(client):
    base = project(client)
    old_path = f'{base}/learning/submissions/{STAGE}'
    old = client.post(old_path, json={'attempt':'旧版判断', 'reflection':'继续核对'})
    assert old.status_code == 201
    note = {'attempt':'旧草稿', 'citations':[{'id':'missing-artifact', 'version':'user-evidence-1',
            'line_from':1, 'line_to':1, 'relation':'SUPPORTS', 'reason':'原证据找不到。'}]}
    saved = client.put(f'{base}/learning/{STAGE}', json={'revision':0, 'content':note})
    assert saved.status_code == 200
    assert client.get(f'{base}/learning/materials/missing-artifact').status_code == 404
    assert client.get(base+'/learning').json() == [saved.json()]
    assert client.get(old_path).json() == [old.json()]
    assert old.json()['content']['feedback']['rubric_version'] == 'generic-se-evidence-1'
    assert client.get(f'{base}/learning/v2/submissions/{STAGE}').json()['items'] == []
