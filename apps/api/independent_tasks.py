"""Project-scoped routes for independent teaching challenges."""
from contextlib import contextmanager
import subprocess
from typing import Annotated, Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select, text

from intentflow_core import independent_tasks as tasks
from intentflow_core.models import EngineeringDraft, Project
from intentflow_core.service import Service


CommitHash = Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{40}$')]
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=3000)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class RequestInput(StrictInput):
    request_id: str = Field(min_length=8, max_length=128)


class Create(RequestInput):
    task_definition_id: str = Field(min_length=1, max_length=80)
    expected_basis: dict
    confirmed: Literal[True]


class Draft(StrictInput):
    symptom: ShortText
    hypothesis: ShortText
    evidence_refs: list[Annotated[str, StringConstraints(min_length=1, max_length=240)]] = Field(max_length=24)
    change_scope: ShortText
    verification_plan: ShortText


class Hint(RequestInput):
    level: int = Field(ge=1, le=3)
    confirmed: Literal[True]


class Verify(RequestInput):
    final_commit: CommitHash


class Submit(Verify):
    verification_id: str = Field(min_length=1, max_length=80)
    reflection: ShortText


def install_independent_tasks(app, factory, data_root, root):
    router = APIRouter(prefix='/api/projects/{pid}/independent-tasks')

    @contextmanager
    def operation(pid=None):
        with factory.begin() as session:
            if pid is not None:
                if session.get_bind().dialect.name == 'sqlite':
                    session.execute(text('BEGIN IMMEDIATE'))
                else:
                    session.execute(select(Project.id).where(Project.id == pid).with_for_update())
            yield Service(session, data_root, root)

    @router.get('')
    def read(pid: str):
        with operation() as service:
            return tasks.listing(service, pid)

    @router.post('', status_code=201)
    def create(pid: str, body: Create, response: Response):
        with operation(pid) as service:
            value, created = tasks.create_task(service, pid, body.model_dump())
        if not created:
            response.status_code = 200
        return value

    @router.get('/{task_id}')
    def detail(pid: str, task_id: str):
        with operation() as service:
            return tasks.project_task(service, tasks.route_task(service, pid, task_id))

    @router.put('/{task_id}/draft')
    def draft(pid: str, task_id: str, body: Draft):
        with operation(pid) as service:
            return tasks.save_draft(service, tasks.route_task(service, pid, task_id), body.model_dump())

    @router.post('/{task_id}/hints', status_code=201)
    def hint(pid: str, task_id: str, body: Hint, response: Response):
        with operation(pid) as service:
            value, created = tasks.request_hint(service, tasks.route_task(service, pid, task_id), body.model_dump())
        if not created:
            response.status_code = 200
        return value

    @router.post('/{task_id}/verify-and-run', status_code=201)
    def verify(pid: str, task_id: str, body: Verify, response: Response):
        with operation(pid) as service:
            value, specification = tasks.begin_verification(service, tasks.route_task(service, pid, task_id),
                                                            body.model_dump())
        if specification is None:
            response.status_code = 200
            return value
        try:
            result = tasks.run_verification(root, data_root, **specification)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
            result = {'status': 'FAILED', 'groups': [], 'error_summary': '固定提交的受控复验未完成。'}
        with operation(pid) as service:
            return tasks.finish_verification(service.s, service.s.get(EngineeringDraft, value['id']), result)

    @router.post('/{task_id}/submit', status_code=201)
    def submit(pid: str, task_id: str, body: Submit, response: Response):
        with operation(pid) as service:
            value, created = tasks.submit(service, tasks.route_task(service, pid, task_id), body.model_dump())
        if not created:
            response.status_code = 200
        return value

    @router.get('/{task_id}/export')
    def export(pid: str, task_id: str):
        with operation() as service:
            content = tasks.export_markdown(service, tasks.route_task(service, pid, task_id))
        return Response(content, media_type='text/markdown',
                        headers={'Content-Disposition': 'attachment; filename="independent-task.md"'})

    app.include_router(router)
