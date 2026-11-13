"""Lifecycle and rollback checks use isolated fixture projects, not student results."""
from pathlib import Path
import pytest
from adapters.git import git, commit
from intentflow_core.models import database, TeachingRound
from intentflow_core.service import Service
from intentflow_core import teaching
from intentflow_core.versioning import VersionConflict


@pytest.fixture
def prepared(tmp_path):
    root=tmp_path/'resources'; source=root/'examples/property-management/case-materials'
    source.mkdir(parents=True); (source/'catalog.json').write_text('[]')
    tests=root/'intentflow_core/teaching_tests'; tests.mkdir(parents=True)
    (tests/'test_round02.py').write_text('"""Isolated release fixture."""\n')
    repo=tmp_path/'repo';repo.mkdir();git(repo,'init','-b','main')
    (repo/'tests').mkdir();(repo/'tests/test_initial.py').write_text('"""Fixture."""\n')
    git(repo,'add','--','tests/test_initial.py')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@invalid','commit','-m','增加交接测试夹具')
    engine,factory=database('sqlite:///'+(tmp_path/'app.db').as_posix())
    with factory.begin() as session:
        svc=Service(session,tmp_path/'data',root)
        p=svc.create_project('轮次夹具');p.repository=str(repo)
        p.details={**p.details,'teaching_mode':True,'teaching_round':1,'teaching_round_status':'ACTIVE'}
        teaching.initialize(svc,p.id);pid=p.id
    yield factory,pid,repo,root
    engine.dispose()


def test_initial_round_and_frozen_write(prepared):
    factory,pid,repo,root=prepared
    with factory.begin() as session:
        svc=Service(session,repo.parent/'data',root)
        assert [session.get(TeachingRound,(pid,n)).status for n in range(1,5)]==['ACTIVE','LOCKED','LOCKED','LOCKED']
        with pytest.raises(VersionConflict):teaching.materials(svc,pid,2)
        with pytest.raises(ValueError):teaching.close(svc,pid,1,'没有正式成果和运行证据不能把本轮标记为结束。')
        session.get(TeachingRound,(pid,1)).status='COMPLETED';session.flush()
        with pytest.raises(VersionConflict):svc.put(pid,'Evidence','不能写入',{'content':'已冻结'})


def finish_fixture(factory,pid,repo):
    with factory.begin() as session:
        row=session.get(TeachingRound,(pid,1));row.status='COMPLETED';row.snapshot={'code_commit':commit(repo,'HEAD')}


def test_handoff_commits_only_next_test(prepared):
    factory,pid,repo,root=prepared;finish_fixture(factory,pid,repo)
    with factory.begin() as session:
        svc=Service(session,repo.parent/'data',root)
        value=teaching.start_next(svc,pid,1)
        assert value['current_round']==2
        assert not (repo/'tests/test_round03.py').exists()
    assert not (repo/'.git/intentflow-round-handoff.json').exists()


def test_database_failure_restores_dedicated_release(prepared):
    factory,pid,repo,root=prepared;finish_fixture(factory,pid,repo);before=commit(repo,'HEAD')
    with pytest.raises(RuntimeError):
        with factory.begin() as session:
            teaching.start_next(Service(session,repo.parent/'data',root),pid,1)
            raise RuntimeError('模拟事务提交前故障')
    assert commit(repo,'HEAD')==before
    assert not (repo/'tests/test_round02.py').exists()
    with factory() as session:assert session.get(TeachingRound,(pid,2)).status=='LOCKED'


def test_later_user_commit_is_never_reverted(prepared):
    factory,pid,repo,root=prepared;finish_fixture(factory,pid,repo)
    with pytest.raises(RuntimeError):
        with factory.begin() as session:
            teaching.start_next(Service(session,repo.parent/'data',root),pid,1)
            (repo/'user.txt').write_text('保留用户修改')
            git(repo,'add','--','user.txt');git(repo,'-c','user.name=Fixture','-c','user.email=fixture@invalid','commit','-m','增加用户修改')
            saved=commit(repo,'HEAD');raise RuntimeError('模拟后续故障')
    assert commit(repo,'HEAD')==saved and (repo/'user.txt').read_text()=='保留用户修改'
    assert (repo/'.git/intentflow-round-handoff.json').is_file()
