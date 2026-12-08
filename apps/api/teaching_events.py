"""Project-scoped fourth-round teaching event routes."""
from contextlib import contextmanager
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from intentflow_core import maintenance_contracts, teaching_events, teaching_event_replay
from intentflow_core.models import EngineeringDraft
from intentflow_core.service import Service


class Expected(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    expected_basis: dict


class Trigger(Expected):
    event_id: str = Field(min_length=1, max_length=100)
    definition_revision: str = Field(min_length=1, max_length=50)
    request_id: str = Field(min_length=8, max_length=128)


class Confirm(Expected):
    request_id: str = Field(min_length=8, max_length=128)
    confirmed: Literal[True]


class Replay(Expected):
    fixed_commit: str = Field(pattern=r'^[a-f0-9]{40}$')
    request_id: str = Field(min_length=8, max_length=128)
    historical: bool = False


class Rebase(Confirm):
    reason: str = Field(min_length=10, max_length=3000)


class Resolve(Expected):
    execution_id: str = Field(min_length=1, max_length=200)
    request_id: str = Field(min_length=8, max_length=128)
    explanation: str = Field(min_length=20, max_length=3000)


def install_teaching_events(app, factory, data_root, root):
    router = APIRouter(prefix='/api/projects/{pid}/teaching/events')

    @contextmanager
    def operation(*, write=False):
        with factory.begin() as session:
            if write and session.get_bind().dialect.name == 'sqlite':
                session.execute(text('BEGIN IMMEDIATE'))
            yield Service(session, data_root, root)

    @router.get('')
    def read(pid: str):
        with operation() as service:
            return teaching_events.list_events(service, pid)

    @router.post('/trigger', status_code=201)
    def trigger(pid: str, body: Trigger, response: Response):
        with operation(write=True) as service:
            result, created = teaching_events.trigger(service, pid, body.event_id, body.definition_revision,
                                                      body.expected_basis, body.request_id)
        if not created:
            response.status_code = 200
        return result

    @router.post('/{instance_id}/contract-previews', status_code=201)
    def preview(pid: str, instance_id: str, body: Expected):
        with operation(write=True) as service:
            return maintenance_contracts.preview(service, pid, instance_id, body.expected_basis)

    @router.post('/{instance_id}/contract-previews/{preview_id}/apply', status_code=201)
    def apply(pid: str, instance_id: str, preview_id: str, body: Confirm, response: Response):
        with operation(write=True) as service:
            result, created = maintenance_contracts.apply(service, pid, instance_id, preview_id,
                                                          body.expected_basis, body.request_id)
        if not created:
            response.status_code = 200
        return result

    @router.post('/{instance_id}/replays', status_code=201)
    def replay(pid: str, instance_id: str, body: Replay, response: Response):
        with operation(write=True) as service:
            record, created = teaching_event_replay.prepare(service, pid, instance_id, body.fixed_commit,
                body.expected_basis, body.request_id, body.historical)
            repository_path = service.project(pid).repository
        if not created:
            response.status_code = 200
            return record
        result = teaching_event_replay.run(root, data_root, repository_path, record)
        with operation(write=True) as service:
            return teaching_event_replay.complete(service.s, service.s.get(EngineeringDraft, record['id']), result)

    @router.post('/{instance_id}/rebase')
    def rebase(pid: str, instance_id: str, body: Rebase):
        with operation(write=True) as service:
            return teaching_events.rebase(service, pid, instance_id, body.expected_basis, body.reason, body.request_id)

    @router.post('/{instance_id}/resolve')
    def resolve(pid: str, instance_id: str, body: Resolve):
        with operation(write=True) as service:
            return teaching_events.resolve(service, pid, instance_id, body.execution_id, body.expected_basis,
                                           body.explanation, body.request_id)

    app.include_router(router)
