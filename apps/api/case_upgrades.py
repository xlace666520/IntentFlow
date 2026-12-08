"""Preview and apply a versioned teaching case on a project copy."""
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from intentflow_core.case_upgrades import apply, preview
from intentflow_core.service import Service


class UpgradePreview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    case_version: str = Field(min_length=1, max_length=80)


class UpgradeApply(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_basis: dict
    confirmed: Literal[True]
    request_id: str = Field(min_length=8, max_length=128)


def install_case_upgrades(app, factory, data_root, root):
    router = APIRouter(prefix='/api')

    @router.post('/projects/{pid}/case-upgrades/preview', status_code=201)
    def preview_upgrade(pid: str, body: UpgradePreview):
        with factory.begin() as session:
            return preview(Service(session,data_root,root), pid, body.case_version)

    @router.post('/projects/{pid}/case-upgrades/{preview_id}/apply')
    def apply_upgrade(pid: str, preview_id: str, body: UpgradeApply):
        with factory.begin() as session:
            if session.get_bind().dialect.name == 'sqlite':
                session.execute(text('BEGIN IMMEDIATE'))
            return apply(Service(session,data_root,root), pid, preview_id, body.expected_basis, body.request_id)

    app.include_router(router)
