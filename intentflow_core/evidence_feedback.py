"""Bounded rule feedback over author-owned material facts and student citations."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from intentflow_core.case_materials import catalog
from intentflow_core.learning_support import materials as visible_materials
from sqlalchemy import select

from intentflow_core.evidence_protocol import SUBMISSION_KIND, TOPIC_DATA, TOPICS, normalized_lines
from intentflow_core.models import EngineeringDraft, TeachingRound, serialize
from intentflow_core.teaching import is_teaching_case
from intentflow_core.versioning import VersionConflict, digest


RULE_DATA = json.loads((Path(__file__).parent / 'data/evidence/rules.json').read_text(encoding='utf-8'))
RULES = {rule['topic_id']: rule for rule in RULE_DATA['rules']}
POLICY = json.loads((Path(__file__).parent / 'data/evidence/policy.json').read_text(encoding='utf-8'))
RULESET_HASH = digest({'topics': TOPIC_DATA, 'rules': RULE_DATA, 'policy': POLICY})
RUBRIC_VERSION = RULE_DATA['rubric_version']
FEEDBACK_KIND = 'LEARNING_FEEDBACK'
ADVICE_KIND = 'LEARNING_FEEDBACK_ADVICE'

NEGATIVE_PREFIX = re.compile(POLICY['negative_prefix_pattern'])


@lru_cache(maxsize=4)
def trusted_materials(root):
    rows = list(catalog(root))
    choice = 'decisions/choice-cards.md'
    path = Path(root) / 'examples/property-management/case-materials' / choice
    rows.append({'id': 'property-decision-choice-cards', 'version': 'property-decisions-1',
                 'file': choice, 'content': path.read_text(encoding='utf-8'), 'round': None})
    return {row['id']: {'fingerprint': (row['version'], 'case-materials/' + row['file'],
                         hashlib.sha256(normalized_lines(row['content'])[0].encode()).hexdigest()),
                       'rounds': (row['round'],) if row['round'] is not None else (3, 4)} for row in rows}


def canonical_material_id(ref):
    if (ref.get('material_id') == 'property-decision-cards-1'
            and ref.get('origin') == 'case-materials/decisions/choice-cards.md'
            and ref.get('source_version') == 'property-decisions-1'):
        return 'property-decision-choice-cards'
    return ref.get('material_id')


def covers(ref, source, span):
    return (ref['material_id'] == source and ref['line_from'] <= span[0]
            and ref['line_to'] >= span[1])


def affirms_overclaim(text, topic_id, phrases):
    patterns = [*map(re.escape, phrases), *POLICY['affirmative_overclaim_patterns'].get(topic_id, [])]
    return any(not NEGATIVE_PREFIX.search(text[max(0, match.start() - 14):match.start()])
               for pattern in patterns for match in re.finditer(pattern, text))


def evaluate_claim(claim, citations, root, applicable=True):
    topic_id = claim['topic_id']
    topic = TOPICS.get(topic_id)
    if topic is None or not applicable:
        return {'claim_id': claim['claim_id'], 'topic_id': topic_id,
                'criterion_id': 'UNCLASSIFIED_FREE_TEXT', 'verdict': 'REVIEW_REQUIRED', 'source_refs': [],
                'gap': '系统已核对引用位置。判断的推理需要人工检视。', 'next_action': '结合原文和验证结果人工核对。'}

    rule = RULES[topic_id]
    materials = trusted_materials(root)
    support_source, limit_source = rule['required_sources_any']
    support_span = POLICY['primary_spans'].get(topic_id) or rule['required_spans'][support_source]
    limit_span = rule['required_spans'][limit_source]
    registered = set(topic['eligible_sources']) | set(rule['required_spans'])
    related = []
    for ref in citations:
        if ref['claim_id'] != claim['claim_id'] or ref['source_type'] != 'material':
            continue
        material = canonical_material_id(ref)
        if (material in registered and materials.get(material, {}).get('fingerprint')
                == (ref.get('source_version'), ref.get('origin'), ref.get('lf_sha256'))):
            related.append({**ref, 'material_id':material})
    direct = [ref for ref in related if covers(ref, support_source, support_span)]
    limits = [ref for ref in related if covers(ref, limit_source, limit_span)]
    executions = [ref for ref in citations if ref['claim_id'] == claim['claim_id'] and ref['source_type'] == 'execution'
                  and (f"execution:{ref.get('execution_kind')}" in registered or 'execution:*' in registered)]
    span_ids = {'direct': {ref['citation_id'] for ref in direct}, 'limits': {ref['citation_id'] for ref in limits}}
    material_ids = span_ids['direct'] | span_ids['limits']
    scope_ids = material_ids | {ref['citation_id'] for ref in executions}
    expected = rule['expected_predicates']
    checked = {condition['predicate_id']: condition['value'] for condition in claim['conditions']
               if material_ids.intersection(condition['citation_ids']) and condition['predicate_id'] in expected
               and type(condition['value']) is type(expected[condition['predicate_id']])}
    matched = {ref for condition in claim['conditions'] if condition['predicate_id'] in checked
               for ref in condition['citation_ids']}
    requirements = POLICY['condition_spans'].get(topic_id, {})
    bound = all(span_ids[requirements[condition['predicate_id']]].intersection(condition['citation_ids'])
                for condition in claim['conditions'] if condition['predicate_id'] in requirements)
    direct_support = any(ref['relation'] == 'SUPPORTS' and ref['citation_id'] in matched for ref in direct)
    limiting_evidence = any(ref['relation'] == 'LIMITS' and ref['citation_id'] in matched for ref in limits)
    overclaimed = affirms_overclaim(claim['text'], topic_id, rule['overclaim_guards'])

    if not scope_ids:
        key = 'INSUFFICIENT_IRRELEVANT'
    elif not direct and checked.keys() != expected.keys():
        key = 'INSUFFICIENT_MISSING_CONTROL'
    elif overclaimed or any(value != expected[name] for name, value in checked.items()):
        key = 'CONFLICTED_FACT'
    elif checked != expected:
        key = 'INSUFFICIENT_MISSING_CONTROL'
    elif any(ref['relation'] != 'LIMITS' and ref not in direct for ref in limits):
        key = 'CONFLICTED_RELATION'
    elif direct and not any(ref['relation'] == 'SUPPORTS' for ref in direct) and not limits:
        key = 'CONFLICTED_RELATION'
    elif direct_support and limiting_evidence and bound:
        key = 'SUPPORTED'
    elif limiting_evidence and not direct_support:
        key = 'LIMITED'
    else:
        key = 'INSUFFICIENT_MISSING_CONTROL'
    verdict = key.split('_', 1)[0]
    return {'claim_id': claim['claim_id'], 'topic_id': topic_id, 'verdict': verdict,
            'criterion_id': rule['criteria'][key], 'source_refs': sorted(scope_ids), **rule['messages'][verdict]}


def visible_topics(service, project, round_no):
    if project.details.get('case_id') == 'campus-enrollment':
        from intentflow_core.cases.campus_feedback import topic_data
        return [topic for topic in topic_data().values() if round_no in topic['applicable_rounds']]
    if project.details.get('example_kind') != TOPIC_DATA['case_id']:
        return []
    materials = trusted_materials(service.root)
    available = {canonical_material_id({'material_id':item.data.get('material_id'), 'origin':item.data.get('origin'),
                                       'source_version':item.data.get('material_version')})
                 for item in visible_materials(service, project.id)} if round_no == project.details.get('teaching_round') else None
    return [{key: topic[key] for key in ('topic_id', 'title', 'applicable_rounds', 'predicates')}
            for topic in TOPICS.values() if round_no in topic['applicable_rounds']
            and all(round_no in materials[source]['rounds'] and (available is None or source in available)
                    for source in RULES[topic['topic_id']]['required_sources_any'])]


def read_submission(service, pid, submission_id):
    item = service.s.get(EngineeringDraft, submission_id)
    if not item or item.project_id != pid or item.kind != SUBMISSION_KIND:
        raise ValueError('本项目没有该结构化提交')
    return serialize(item)


def attempts_query(pid, submission_id):
    return select(EngineeringDraft).where(EngineeringDraft.project_id == pid, EngineeringDraft.kind == FEEDBACK_KIND,
                                          EngineeringDraft.content['submission_id'].as_string() == submission_id)


def add_attempt(service, submission, attempt_no, request_id=None, previous=None):
    pid = submission['project_id']
    project = service.project(pid)
    data = submission['content']
    teaching_round = data['basis']['round_no']
    round_ = service.s.get(TeachingRound, (pid, teaching_round)) if is_teaching_case(project) else None
    allowed = {topic['topic_id'] for topic in visible_topics(service, project, teaching_round)}
    enabled = bool(project.details.get('ai', {}).get('enabled'))
    rubric, ruleset = RUBRIC_VERSION,RULESET_HASH
    campus = project.details.get('case_id') == 'campus-enrollment'
    if campus:
        from intentflow_core.cases import campus_feedback
        rubric, ruleset = campus_feedback.RUBRIC,campus_feedback.RULE_HASH
    items = previous['items'] if previous else [
        campus_feedback.evaluate(service.root,claim,data['citations']) if campus and claim['topic_id'] in allowed
        else evaluate_claim(claim,data['citations'],service.root,claim['topic_id'] in allowed)
        for claim in data['claims']]
    entry = EngineeringDraft(project_id=pid, baseline_id=submission['baseline_id'], kind=FEEDBACK_KIND,
        status='CONFIRMED', content={'submission_id': submission['id'], 'attempt_no': attempt_no,
            'request_id': request_id, 'rubric_version': previous['rubric_version'] if previous else rubric,
            'ruleset_hash': previous['ruleset_hash'] if previous else ruleset,
            'is_post_freeze_supplement': bool(round_ and round_.status == 'COMPLETED'),
            'status': 'PENDING_MODEL' if enabled else 'COMPLETED', 'items': items,
            'provider_advice': {'enabled': enabled, 'provider_status': 'PENDING' if enabled else 'DISABLED',
                                'suggestions': [], 'error_summary': ''}})
    service.s.add(entry)
    service.s.flush()
    return serialize(entry)


def retry(service, pid, submission_id, request_id, expected_attempt):
    submission = read_submission(service, pid, submission_id)
    rows = attempts_query(pid, submission_id)
    latest = service.s.scalar(rows.order_by(EngineeringDraft.content['attempt_no'].as_integer().desc()).limit(1))
    prior = service.s.scalar(rows.where(EngineeringDraft.content['request_id'].as_string() == request_id))
    if prior:
        if prior.content['attempt_no'] != expected_attempt + 1:
            raise VersionConflict('该请求编号已用于其他反馈版本')
        return submission, serialize(prior), False
    if latest is None or latest.content['attempt_no'] != expected_attempt:
        raise VersionConflict('反馈版本已变化，请先加载最新反馈')
    entry = add_attempt(service, submission, expected_attempt + 1, request_id, latest.content)
    return submission, entry, True


def attach_advice(service, attempt, output):
    row = EngineeringDraft(project_id=attempt['project_id'], baseline_id=attempt['baseline_id'], kind=ADVICE_KIND,
                           status='CONFIRMED', content={'feedback_id': attempt['id'], **output})
    service.s.add(row)
    service.s.flush()


def display_feedback(service, attempt):
    if attempt['content']['status'] != 'PENDING_MODEL':
        return attempt
    note = service.s.scalar(select(EngineeringDraft).where(
        EngineeringDraft.project_id == attempt['project_id'], EngineeringDraft.kind == ADVICE_KIND,
        EngineeringDraft.content['feedback_id'].as_string() == attempt['id']))
    if not note:
        return attempt
    advice = {key: value for key, value in note.content.items() if key != 'feedback_id'}
    status = 'COMPLETED' if advice['provider_status'] == 'SUCCEEDED' else 'PARTIAL_MODEL_FAILED'
    return {**attempt, 'content': {**attempt['content'], 'status': status, 'provider_advice': advice}}


def feedback_history(service, pid, submission_id, after, limit):
    read_submission(service, pid, submission_id)
    sequence = EngineeringDraft.content['attempt_no'].as_integer()
    rows = attempts_query(pid, submission_id).where(sequence > after).order_by(sequence).limit(limit + 1)
    items = [display_feedback(service, serialize(row)) for row in service.s.scalars(rows)]
    return {'items': items[:limit], 'next_cursor': items[limit - 1]['content']['attempt_no'] if len(items) > limit else None}


def latest_feedback(service, pid, submission_id):
    attempt = service.s.scalar(attempts_query(pid, submission_id).order_by(
        EngineeringDraft.content['attempt_no'].as_integer().desc()).limit(1))
    return display_feedback(service, serialize(attempt)) if attempt else None
