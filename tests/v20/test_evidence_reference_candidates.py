"""Evidence candidates cite selected sources, while old drafts stay editable."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from intentflow_core.property_teaching import reference_draft
from tests.v20.test_property_case import client, project, candidate, review
from tests.v20.test_decision_options import decision_case, preview
from tests.v20.test_decision_apply_recovery import apply


@pytest.mark.parametrize('number', [1, 2, 3, 4])
def test_reference_quotes_selected_source_instead_of_round_placeholder(number):
    service = SimpleNamespace(project=lambda _: SimpleNamespace(details={
        'example_kind': 'property-management', 'teaching_mode': True,
        'teaching_round': number,
    }))
    sources = [{'id': 'observation-17', 'kind': 'Evidence', 'title': '独立观察记录',
        'data': {'content': '# 观察记录\n\n所属：课堂观察。\n\n工单 K17 的负责人栏为空，尚未核查原因。',
                 'material_version': 'observation-v2', 'source_label': '学生观察',
                 'evidence_kind': '观察记录', 'teaching_round': number}}]
    result = reference_draft('evidence-analysis', service, None, sources=sources)
    support = '\n'.join(result['supporting_evidence'])
    assert '独立观察记录' in support
    assert 'observation-v2' in support and 'observation-17' in support
    assert '第5行' in support
    assert '工单 K17 的负责人栏为空，尚未核查原因。' in support
    assert '独立虚构材料' not in support and '确认前补充' not in support
    assert '测试通过' not in support


def test_reference_without_source_cannot_invent_support():
    service = SimpleNamespace(project=lambda _: SimpleNamespace(details={
        'example_kind': 'property-management', 'teaching_mode': True, 'teaching_round': 1,
    }))
    assert reference_draft('evidence-analysis', service, None, sources=[])['supporting_evidence'] == []


def test_runtime_source_keeps_actual_execution_content():
    service = SimpleNamespace(project=lambda _: SimpleNamespace(details={
        'example_kind': 'property-management', 'teaching_mode': True, 'teaching_round': 1,
    }))
    source = {'id': 'runtime-3', 'kind': 'RuntimeEvidence', 'title': '本地失败记录',
              'data': {'content': '权限场景执行失败，退出码为1。'}}
    support = '\n'.join(reference_draft('evidence-analysis', service, None, sources=[source])['supporting_evidence'])
    assert 'runtime-3' in support and '权限场景执行失败，退出码为1。' in support
    assert 'unversioned' in support
    assert '通过' not in support


def assert_input_citations(run):
    evidence = [s for s in run['inputs']['sources'] if s['kind'] in {'Evidence', 'RuntimeEvidence'}]
    support = '\n'.join(run['suggestion']['supporting_evidence'])
    assert evidence
    assert '独立虚构材料' not in support and '确认前补充' not in support
    # Every selected, nonempty material is traceable to its own immutable input.
    for source in evidence:
        assert source['id'] in support
        assert source['title'] in support
        assert source['data'].get('material_version', 'unversioned') in support
    return support


def test_manual_candidate_uses_current_inputs_and_can_be_confirmed(client):
    p = project(client)
    review(client, p['id'], candidate(client, p['id'], 'project-context'))
    run = candidate(client, p['id'], 'problem-evidence')
    support = assert_input_citations(run)
    assert 'round-03/' not in support and 'round-04/' not in support
    review(client, p['id'], run)


@pytest.mark.parametrize('option', ['A', 'B', 'C'])
def test_third_round_reference_uses_applied_option_inputs(decision_case, option):
    c, p, _, _ = decision_case
    apply(c, p['id'], preview(c, p['id'], option).json())
    review(c, p['id'], candidate(c, p['id'], 'project-context'))
    run = candidate(c, p['id'], 'problem-evidence')
    support = assert_input_citations(run)
    assert 'round-04/' not in support
    for other in {'A', 'B', 'C'} - {option}:
        assert f'option-{other}/' not in support
    review(c, p['id'], run)


def test_placeholder_draft_is_retained_but_cannot_be_confirmed(client):
    p = project(client); pid = p['id']
    review(client, pid, candidate(client, pid, 'project-context'))
    run = candidate(client, pid, 'problem-evidence')
    output = deepcopy(run['suggestion'])
    output['supporting_evidence'] = ['第1轮独立虚构材料', '确认前补充具体材料条目和当前版本观察']
    fields = {k: '\n'.join(v) if isinstance(v, list) else v for k, v in output.items()}
    path = f"/api/projects/{pid}/runs/{run['id']}/draft"
    response = client.put(path, json={'revision': 0, 'fields': fields, 'checks': []})
    assert response.status_code == 200, response.text
    errors = response.json()['validation_errors']
    assert {e['field'] for e in errors} >= {'supporting_evidence[0]', 'supporting_evidence[1]'}
    assert client.get(path).json()['fields'] == fields
    result = review(client, pid, run, expected=400, output=output)
    assert '支持证据' in str(result)
    assert client.get(path).json()['fields'] == fields
