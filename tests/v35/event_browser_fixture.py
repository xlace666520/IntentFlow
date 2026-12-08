"""Seed earlier teaching stages for browser tests that exercise round four."""
from contextlib import closing
from pathlib import Path
from shutil import copyfile

from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from adapters.git import commit, git
from apps.api.main import ROOT
from intentflow_core import teaching
from intentflow_core.case_contracts import for_project
from intentflow_core.models import Project, TeachingRound
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning
from tests.v20.test_property_rounds import implement_fixture, run_official
from tests.v35.test_event_triggers_and_contracts import move_to_round_four


def install(app, data):
    factory = sessionmaker(app.state.engine, expire_on_commit=False)
    router = APIRouter()

    @router.post('/__test__/maintenance')
    def seed():
        with closing(TestClient(app)) as client:
            response = client.post('/api/projects', json={'name':'第四轮维护浏览器演练','mode':'property'})
            assert response.status_code == 201, response.text
            project = response.json()
            pid = project['id']
            with factory.begin() as session:
                row = session.get(Project, pid)
                row.details = {**row.details,'teaching_round':3,'decision_workflow':'finite-1'}
                for number in (1, 2):
                    session.get(TeachingRound, (pid, number)).status = 'COMPLETED'
                session.get(TeachingRound, (pid, 3)).status = 'ACTIVE'
                teaching.load_materials(Service(session, data, ROOT), pid, 3)
            _, _, repo, _ = move_to_round_four((client, project, factory, data), 'A')
        for number in (1, 2, 3):
            implement_fixture(repo, number)
        for number in (2, 3, 4):
            name = f'test_round{number:02}.py'
            copyfile(ROOT/'intentflow_core/teaching_tests'/name, repo/'tests'/name)
        git(repo,'add','--','.')
        git(repo,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','浏览器验收前置案例代码')
        return {'id':pid,'name':project['name']}

    @router.post('/__test__/maintenance/{pid}/advance')
    def advance(pid: str):
        with factory.begin() as session:
            service = Service(session, data, ROOT)
            project = service.project(pid)
            repo = Path(project.repository)
            fixed = commit(repo, 'HEAD')
            version = Versioning(session)
            version.confirm(pid, version.ensure(pid).baseline_id, [], '浏览器夹具调整第四轮基线', code_commit=fixed)
            sources = []
            for kind in ('Context','Problem','Specification'):
                sources = [service.put(pid, kind, '浏览器验收前置成果', {}, sources).id]
            contract = for_project(project)
            intent = service.put(pid,'EngineeringIntent','浏览器验收工程意图',{
                'allowed_scope':contract['allowed_scope'], 'protected_scope':contract['protected_scope']},sources)
            change = service.put(pid,'ChangeRecord','浏览器验收变更记录',{
                'baseline_commit':fixed,'status':'OPEN'},[intent.id],workflow_step='software-change')
            return {'change_id':change.id}

    @router.post('/__test__/maintenance/{pid}/passed')
    def passed(pid: str):
        with factory.begin() as session:
            service = Service(session, data, ROOT)
            repo = Path(service.project(pid).repository)
            fixed = commit(repo,'HEAD')
            result = run_official(repo)
            assert result.returncode == 0, result.stdout+result.stderr
            change = next(row for row in Versioning(session).current_artifacts(pid) if row.kind == 'ChangeRecord')
            assert change.data.get('final_commit') == fixed
            verified = service.put(pid,'Verification','已执行第四轮正式回归',{
                'final_commit':fixed,'status':'PASS'},[change.id],actor='deterministic-engine')
            runtime = service.put(pid,'RuntimeEvidence','浏览器验收运行证据夹具',{
                'source':'受控业务代码执行','code_commit':fixed,
                'metrics':{'core_closed':1,'persistence_ok':1},
                'after':{'persistence_scope':'current_round_state','option_id':'A'}},[verified.id])
            service.put(pid,'EngineeringEvaluation','浏览器验收评估夹具',{
                'implementation_result':'PASS','field_outcome':'PASS'},[verified.id,runtime.id])
        return {'fixed_commit':fixed}

    first_added = len(app.router.routes)
    app.include_router(router)
    fixtures = app.router.routes[first_added:]
    del app.router.routes[first_added:]
    app.router.routes[:0] = fixtures
