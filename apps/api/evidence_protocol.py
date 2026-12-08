"""HTTP types and routes for immutable V2 learning submissions."""
from contextlib import contextmanager
import logging
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr
from sqlalchemy import text

from apps.api.learning import Stage
from intentflow_core import evidence_feedback, evidence_protocol
from intentflow_core.learning_support import learning_round
from intentflow_core.learning_comparison import comparison
from intentflow_core.service import Service


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


Identifier = Annotated[str, Field(min_length=1, max_length=200)]


class Basis(Strict):
    project_id: Identifier
    round_no: int = Field(ge=1)
    baseline_id: Identifier
    generation: int = Field(ge=0)
    case_version: Identifier | None
    contract_hash: Identifier | None
    decision_revision_id: Identifier | None


class Answers(Strict):
    attempt: str = Field(min_length=1, max_length=10000)
    evidence: str = Field(default='', max_length=10000)
    reflection: str = Field(min_length=1, max_length=10000)
    checked: list[Identifier] = Field(default_factory=list, max_length=20)


class Condition(Strict):
    predicate_id: Identifier
    value: StrictBool | StrictInt | StrictStr
    citation_ids: list[Identifier] = Field(max_length=30)


class Claim(Strict):
    claim_id: Identifier
    answer_field: Literal['attempt', 'evidence', 'reflection']
    text: str = Field(min_length=1, max_length=2000)
    topic_id: Identifier | None = None
    topic_schema_version: Identifier | None = None
    conditions: list[Condition] = Field(default_factory=list, max_length=20)


class Citation(Strict):
    citation_id: Identifier
    claim_id: Identifier
    source_id: Identifier
    relation: Literal['SUPPORTS', 'CONFLICTS', 'LIMITS']
    reason: str = Field(min_length=10, max_length=3000)


class MaterialCitation(Citation):
    source_type: Literal['material']
    source_version: Identifier
    line_from: int = Field(ge=1)
    line_to: int = Field(ge=1)


class ExecutionCitation(Citation):
    source_type: Literal['execution']
    code_commit: str = Field(pattern=r'^[0-9a-f]{7,40}$')


class Submission(Strict):
    request_id: str = Field(min_length=8, max_length=128)
    expected_basis: Basis
    answers: Answers
    claims: list[Claim] = Field(min_length=1, max_length=20)
    citations: list[Annotated[MaterialCitation | ExecutionCitation, Field(discriminator='source_type')]] = Field(
        min_length=1, max_length=30)
    parent_submission_id: Identifier | None = None


class FeedbackRetry(Strict):
    request_id: str = Field(min_length=8, max_length=128)
    expected_feedback_attempt: int = Field(ge=1)


LOGGER = logging.getLogger(__name__)
ADVICE_SKILL = {
    'id': 'evidence-advice',
    'instructions': '仅提供帮助学习者核对引文和完善表达的追问。只输出建议列表，不判定判断是否正确，不要求执行命令。',
    'output_schema': {'type': 'object', 'additionalProperties': False, 'required': ['suggestions'],
                      'properties': {'suggestions': {'type': 'array', 'maxItems': 5,
                                                    'items': {'type': 'string', 'maxLength': 800}}}},
}


def install_evidence_protocol(app, factory, data_root, root, provider_client=None):
    router = APIRouter(prefix='/api/projects/{pid}/learning/v2')

    @contextmanager
    def write_operation():
        with factory.begin() as session:
            if session.get_bind().dialect.name == 'sqlite':
                session.execute(text('BEGIN IMMEDIATE'))
            yield Service(session, data_root, root)

    def finish_advice(submission, attempt):
        if attempt['content']['status'] != 'PENDING_MODEL':
            return attempt
        pid = submission['project_id']
        content = submission['content']
        safe_citations = [{key: citation[key] for key in ('citation_id', 'title', 'relation', 'excerpt') if key in citation}
                          for citation in content['citations']]
        claims = [{'claim_id': claim['claim_id'], 'text': claim['text']} for claim in content['claims']]
        try:
            with factory() as session:
                provider = Service(session, data_root, root).project_provider(pid, provider_client)
            output, _ = provider.suggest(ADVICE_SKILL, {'claims': claims, 'citations': safe_citations})
            advice = {'enabled': True, 'provider_status': 'SUCCEEDED', 'suggestions': output['suggestions'],
                      'error_summary': ''}
        except (ValueError, httpx.HTTPError) as error:
            LOGGER.warning('Evidence advice failed for submission %s (%s)', submission['id'], type(error).__name__)
            advice = {'enabled': True, 'provider_status': 'FAILED', 'suggestions': [],
                      'error_summary': '模型建议暂不可用，可以从本次提交重新请求。'}
        with write_operation() as service:
            evidence_feedback.attach_advice(service, attempt, advice)
            return evidence_feedback.display_feedback(service, attempt)

    @router.get('/topics')
    def topics(pid: str, round_no: Annotated[int | None, Query(ge=1)] = None, stage: Stage | None = None):
        with factory.begin() as session:
            service = Service(session, data_root, root)
            project = service.project(pid)
            active = learning_round(project)
            if round_no is not None and round_no > active:
                raise ValueError('教学轮次尚未开放')
            return {'topic_schema_version': evidence_protocol.TOPIC_DATA['topic_schema_version'],
                    'topics': evidence_feedback.visible_topics(service, project, round_no or active)}

    @router.get('/comparisons')
    def compare(pid: str, left_id: Annotated[str, Query(min_length=1, max_length=200)],
                right_id: Annotated[str, Query(min_length=1, max_length=200)]):
        with factory.begin() as session:
            return comparison(Service(session, data_root, root), pid, left_id, right_id)

    @router.post('/submissions/{stage}', status_code=201)
    def submit(pid: str, stage: Stage, body: Submission, response: Response):
        with write_operation() as service:
            result, created = evidence_protocol.submit(service, pid, stage, body.model_dump())
            if created:
                entry = evidence_feedback.add_attempt(service, result, 1)
            else:
                attempts = evidence_feedback.feedback_history(service, pid, result['id'], 0, 1)['items']
                entry = attempts[0] if attempts else None
        if not created:
            response.status_code = 200
        else:
            entry = finish_advice(result, entry)
        return {**result, 'feedback': entry}

    @router.get('/submissions/{stage}')
    def history(pid: str, stage: Stage, round_no: Annotated[int | None, Query(ge=1)] = None,
                cursor: Annotated[str | None, Query(max_length=256)] = None,
                limit: Annotated[int, Query(ge=1, le=100)] = 20):
        with factory.begin() as session:
            service = Service(session, data_root, root)
            result = evidence_protocol.list_submissions(service, pid, stage, round_no, cursor, limit)
            for entry in result['items']:
                entry['feedback'] = evidence_feedback.latest_feedback(service, pid, entry['id'])
            return result

    @router.get('/submissions/{submission_id}/feedback')
    def feedback(pid: str, submission_id: str, cursor: Annotated[int, Query(ge=0)] = 0,
                 limit: Annotated[int, Query(ge=1, le=100)] = 20):
        with factory.begin() as session:
            return evidence_feedback.feedback_history(Service(session, data_root, root), pid, submission_id, cursor, limit)

    @router.post('/submissions/{submission_id}/feedback-retries', status_code=201)
    def retry(pid: str, submission_id: str, body: FeedbackRetry, response: Response):
        with write_operation() as service:
            result, entry, created = evidence_feedback.retry(service, pid, submission_id, body.request_id,
                                                            body.expected_feedback_attempt)
            if not created:
                entry = evidence_feedback.display_feedback(service, entry)
        if not created:
            response.status_code = 200
            return entry
        return finish_advice(result, entry)

    app.include_router(router)
