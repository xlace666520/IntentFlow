"""Prepare a completed disposable project for the actual browser task flow."""
from pathlib import Path
from shutil import copyfile

from fastapi import APIRouter
from sqlalchemy.orm import sessionmaker

from adapters.git import commit, git
from apps.api.main import ROOT
from intentflow_core.case_adapter import ADAPTER_REGISTRY
from intentflow_core.models import TeachingRound
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning


def commit_fixture(repo, message):
    git(repo,'add','--','.')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m',message)
    return commit(repo,'HEAD')


def install(app, data):
    factory = sessionmaker(app.state.engine, expire_on_commit=False)
    router = APIRouter(prefix='/__test__/independent')

    @router.post('')
    def seed():
        with factory.begin() as session:
            service=Service(session,data,ROOT)
            adapter=ADAPTER_REGISTRY['campus-enrollment']
            project=adapter.create_case_project(service,'浏览器独立排障验收','真实复验，四轮前置为夹具',None,{})
            repo=Path(project.repository)
            for number in range(1,5):
                for name, content in adapter.reference_files(ROOT,number,'Q' if number>=3 else None).items():
                    (repo/name).write_text(content,encoding='utf-8')
                if number>=2:
                    path=adapter.round_test_source(ROOT,number)
                    copyfile(path,repo/'tests'/path.name)
            for name, content in adapter.decision_resource_files(ROOT,'Q').items():
                (repo/name).write_text(content,encoding='utf-8')
            frozen=commit_fixture(repo,'准备校园完整回归代码')
            version=Versioning(session).ensure(project.id)
            for number in range(1,5):
                row=session.get(TeachingRound,(project.id,number))
                row.status='COMPLETED'
                row.snapshot={'code_commit':frozen,'baseline_id':version.baseline_id,'artifact_ids':[]}
            inherited=adapter.compile_decision_contract('Q',4)
            project.details={**project.details,'teaching_round':4,'teaching_round_status':'COMPLETED',
                'agile':{**project.details['agile'],'current_iteration':4},
                'decision_selection':{'option_id':'Q'},'decision_contracts':{'4':inherited}}
            return {'id':project.id,'name':project.name,'frozen':frozen}

    @router.post('/{pid}/{task_id}/repair')
    def repair(pid: str, task_id: str):
        from intentflow_core.independent_tasks import route_task, workspace
        with factory.begin() as session:
            service=Service(session,data,ROOT)
            route_task(service,pid,task_id)
            origin=Path(service.project(pid).repository)
            repo=workspace(service,task_id)
            # Model a student making their own code change. Reuse the exact good
            # campus binaries from the fixture's frozen stage.
            for name in ('waitlist.py','readmodel.py','storage.py'):
                copyfile(origin/name,repo/name)
            return {'commit':commit_fixture(repo,'按验证计划修复独立案例')}

    first = len(app.router.routes)
    app.include_router(router)
    staged = app.router.routes[first:]
    del app.router.routes[first:]
    app.router.routes[:0]=staged
