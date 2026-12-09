"""Claim–evidence submission validation and immutable provenance."""
from base64 import urlsafe_b64decode, urlsafe_b64encode
import hashlib
import json
from pathlib import Path
import re

from sqlalchemy import and_, or_, select

from intentflow_core.case_contracts import definition, for_project
from intentflow_core.learning_support import citation_material, learning_round
from intentflow_core.models import EngineeringDraft, serialize
from intentflow_core.teaching import assert_active, is_teaching_case
from intentflow_core.versioning import VersionConflict, Versioning, digest


SUBMISSION_KIND = 'LEARNING_SUBMISSION_V2'
COMMIT_PATTERN = re.compile(r'^[0-9a-f]{40}$')
TOPIC_DATA = json.loads((Path(__file__).parent / 'data/evidence/topics.json').read_text(encoding='utf-8'))
TOPICS = {topic['topic_id']: topic for topic in TOPIC_DATA['topics']}


def topic_registry(project):
    if project.details.get('case_id') == 'campus-enrollment':
        from intentflow_core.cases.campus_feedback import SCHEMA, topic_data
        return SCHEMA,topic_data()
    return TOPIC_DATA['topic_schema_version'], TOPICS if project.details.get('example_kind')==TOPIC_DATA['case_id'] else {}


def normalized_lines(content):
    normalized = content.replace('\r\n', '\n').replace('\r', '\n')
    return normalized, normalized.split('\n')


def submission_basis(service, pid):
    state = Versioning(service.s).ensure(pid)
    project = service.project(pid)
    teaching = is_teaching_case(project)
    contract = for_project(project) if teaching else {}
    selection = project.details.get('decision_selection') or {}
    contract_hash = (contract.get('contract_hash') or digest(contract if contract.get('case_id') else definition(contract['round']))) if teaching else None
    return {
        'project_id': pid, 'round_no': learning_round(project), 'baseline_id': state.baseline_id,
        'generation': state.generation, 'case_version': project.details.get('scenario_version'),
        'contract_hash': contract_hash,
        'decision_revision_id': selection.get('decision_revision_id') if teaching else None,
    }


def execution_commit(item):
    if item.status != 'CONFIRMED':
        return None
    if item.kind == 'Verification' and item.actor == 'deterministic-engine':
        value = item.data.get('final_commit')
    elif (item.kind == 'RuntimeEvidence' and item.actor == 'controlled-runner'
          and item.data.get('source') == '受控业务代码执行'):
        value = item.data.get('code_commit')
    else:
        return None
    return value if isinstance(value, str) and COMMIT_PATTERN.fullmatch(value) else None


def execution_sources(artifacts):
    return [{'id': item.id, 'title': item.title, 'kind': item.kind, 'code_commit': sha}
            for item in artifacts if (sha := execution_commit(item))]


def verify_citation(citation, visible, teaching):
    if len(citation['reason'].strip()) < 10:
        raise ValueError('引用理由至少需要十个字符')
    artifact = visible.get(citation['source_id'])
    if artifact is None:
        raise ValueError('引用来源不属于当前项目或轮次')
    if citation['source_type'] == 'execution':
        fixed_commit = execution_commit(artifact)
        if not fixed_commit or not fixed_commit.startswith(citation['code_commit']):
            raise ValueError('执行证据与已确认的固定提交不匹配')
        return {**citation, 'code_commit': fixed_commit, 'title': artifact.title,
                'execution_kind': artifact.kind}

    if artifact.kind != 'Evidence' or artifact.status != 'CONFIRMED':
        raise ValueError('引用需指向已登记的原始材料')
    reference = citation_material(artifact, teaching)
    if citation['source_version'] != reference['version']:
        raise ValueError('材料版本不匹配，请重新选择来源')
    original = str(artifact.data.get('content', ''))
    normalized, lines = normalized_lines(original)
    first, last = citation['line_from'], citation['line_to']
    if not 1 <= first <= last <= len(lines):
        raise ValueError('引用行号超出材料范围')
    return {**citation, 'title': artifact.title, 'material_id': reference['material_id'],
            'origin': reference['origin'], 'raw_sha256': reference['hash'],
            'lf_sha256': hashlib.sha256(normalized.encode('utf-8')).hexdigest(),
            'norm_policy': 'lf-v1', 'excerpt': '\n'.join(lines[first - 1:last])}


def claim_citations(claims, citations, project, basis):
    claims_by_id = {item['claim_id']: item for item in claims}
    if len(claims_by_id) != len(claims) or len({item['citation_id'] for item in citations}) != len(citations):
        raise ValueError('主张编号和引用编号各自必须唯一')
    citation_owners = {item['citation_id']: item['claim_id'] for item in citations}
    if not set(citation_owners.values()) <= claims_by_id.keys():
        raise ValueError('每处引用必须绑定本次提交的判断')
    for claim in claims:
        if not claim['text'].strip():
            raise ValueError('判断内容不能为空')
        if claim['topic_id'] is None:
            if claim['conditions'] or claim['topic_schema_version']:
                raise ValueError('未选择主题时请留空主题条件和版本')
            continue
        schema, topics = topic_registry(project)
        topic = topics.get(claim['topic_id'])
        if claim['topic_schema_version'] != schema:
            raise ValueError('判断主题版本已变化，请重新选择主题')
        if not topic or basis['round_no'] not in topic['applicable_rounds']:
            if claim['conditions']:
                raise ValueError('主题条件不适用于当前案例和轮次')
            continue
        types = {item['predicate_id']: {'int': int, 'bool': bool}[item['type']] for item in topic['predicates']}
        seen = set()
        for condition in claim['conditions']:
            predicate = condition['predicate_id']
            if predicate in seen or types.get(predicate) is not type(condition['value']):
                raise ValueError('判断条件编号重复、未登记或类型无效')
            seen.add(predicate)
            if any(citation_owners.get(ref) != claim['claim_id'] for ref in condition['citation_ids']):
                raise ValueError('判断条件只可使用绑定到该判断的引用')


def submissions_query(pid):
    return select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
                                          EngineeringDraft.kind == SUBMISSION_KIND)


def submit(service, pid, stage, payload):
    """Caller acquires the SQLite write lock before reading the request identity."""
    payload_hash = digest(payload)
    rows = submissions_query(pid)
    earlier = service.s.scalar(rows.where(
        EngineeringDraft.content['stage'].as_string() == stage,
        EngineeringDraft.content['request_id'].as_string() == payload['request_id'],
    ))
    if earlier:
        if earlier.content['payload_hash'] != payload_hash:
            raise VersionConflict('相同请求编号的提交内容已经不同')
        return serialize(earlier), False

    assert_active(service, pid)
    basis = submission_basis(service, pid)
    if basis != payload['expected_basis']:
        raise VersionConflict('本轮提交依据已变化，请重新核对当前材料')
    parent_id = payload['parent_submission_id']
    if parent_id:
        previous = service.s.scalar(rows.where(EngineeringDraft.id == parent_id))
        if (not previous or previous.content['stage'] != stage
                or previous.content['basis']['round_no'] != basis['round_no']):
            raise ValueError('父提交必须属于当前项目、轮次和阶段')
    claims = payload['claims']
    citations = payload['citations']
    project = service.project(pid)
    claim_citations(claims, citations, project, basis)
    teaching = is_teaching_case(project)
    visible = {item.id: item for item in Versioning(service.s).current_artifacts(pid)}
    verified = [verify_citation(citation, visible, teaching) for citation in citations]
    item = EngineeringDraft(project_id=pid, baseline_id=basis['baseline_id'], kind=SUBMISSION_KIND,
                            status='CONFIRMED', content={
                                'schema_version': 2, 'stage': stage, 'basis': basis,
                                'request_id': payload['request_id'], 'payload_hash': payload_hash,
                                'parent_submission_id': parent_id, 'answers': payload['answers'],
                                'claims': claims, 'citations': verified,
                            })
    service.s.add(item)
    service.s.flush()
    return serialize(item), True


def list_submissions(service, pid, stage, round_no, cursor, limit):
    project = service.project(pid)
    current = learning_round(project)
    if round_no is not None and not 1 <= round_no <= current:
        raise ValueError('只能查看已开放轮次的学习提交')
    model = EngineeringDraft
    query = submissions_query(pid).where(model.content['stage'].as_string() == stage)
    if round_no is not None:
        query = query.where(model.content['basis']['round_no'].as_integer() == round_no)
    if cursor:
        try:
            timestamp, item_id = urlsafe_b64decode(cursor).decode('ascii').split('|')
        except (ValueError, UnicodeError):
            raise ValueError('提交历史游标无效') from None
        query = query.where(or_(model.created_at < timestamp,
                                and_(model.created_at == timestamp, model.id < item_id)))
    rows = service.s.scalars(query.order_by(model.created_at.desc(), model.id.desc()).limit(limit + 1)).all()
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = urlsafe_b64encode(f'{last.created_at}|{last.id}'.encode('ascii')).decode('ascii')
    return {'items': [serialize(row) for row in rows[:limit]], 'next_cursor': next_cursor}
