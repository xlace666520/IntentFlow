"""HTTP types and routes for immutable V2 learning submissions."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr
from sqlalchemy import text

from apps.api.learning import Stage
from intentflow_core import evidence_protocol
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


def install_evidence_protocol(app, factory, data_root, root):
    router = APIRouter(prefix='/api/projects/{pid}/learning/v2')

    @router.post('/submissions/{stage}', status_code=201)
    def submit(pid: str, stage: Stage, body: Submission, response: Response):
        with factory.begin() as session:
            if session.get_bind().dialect.name == 'sqlite':
                session.execute(text('BEGIN IMMEDIATE'))
            service = Service(session, data_root, root)
            result, created = evidence_protocol.submit(service, pid, stage, body.model_dump())
        if not created:
            response.status_code = 200
        return result

    @router.get('/submissions/{stage}')
    def history(pid: str, stage: Stage, round_no: Annotated[int | None, Query(ge=1)] = None,
                cursor: Annotated[str | None, Query(max_length=256)] = None,
                limit: Annotated[int, Query(ge=1, le=100)] = 20):
        with factory.begin() as session:
            return evidence_protocol.list_submissions(Service(session, data_root, root), pid, stage, round_no, cursor, limit)

    app.include_router(router)
