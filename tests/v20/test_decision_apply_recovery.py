"""Application publishes only registered resources and preserves later student work."""
from pathlib import Path
import pytest
from sqlalchemy.orm import Session
from adapters.git import git, commit
from intentflow_core.models import Project, SkillRun
from intentflow_core.service import Service
from intentflow_core.versioning import VersionConflict
from tests.v20.test_decision_options import decision_case, preview


def apply(c,pid,v,key='request-1',expected=201):
    r=c.post(f"/api/projects/{pid}/property/decisions/{v['preview_id']}/apply",json={
        'confirmed':True,'expected_basis':v['basis'],'request_id':key})
    assert r.status_code==expected,r.text
    return r.json()


def test_apply_binds_contract_and_idempotent_retries(decision_case):
    c,p,factory,_=decision_case;pid=p['id'];repo=Path(p['repository'])
    v=preview(c,pid).json()
    first=apply(c,pid,v)
    from intentflow_core.models import Baseline
    with factory() as s:
        assert s.get(Baseline,first['baseline_id']).code_commit==commit(repo,'HEAD')
    assert (repo/'tests/test_option_B.py').is_file()
    assert apply(c,pid,v)==first
    state=c.get(f'/api/projects/{pid}/property').json()
    assert state['contract']['option_id']=='B'
    assert first['contract_hash']==v['contract_hash']
    assert state['contract']['required_functions']==[['maintenance.py','act'],['readmodel.py','resident_detail']]
    assert first['baseline_id']!=v['basis']['baseline_id']
    other=preview(c,pid,'C').json()
    apply(c,pid,other,expected=409)
    # A new explicit choice is allowed before student edits; old exclusive tests leave scope.
    switched=apply(c,pid,other,key='request-2')
    assert switched['decision_revision_id']!=first['decision_revision_id']
    assert not (repo/'tests/test_option_B.py').exists()
    assert (repo/'tests/test_option_C.py').is_file()


def test_cross_project_and_dirty_or_advanced_code_rejected(decision_case):
    c,p,_,_=decision_case;pid=p['id'];repo=Path(p['repository'])
    v=preview(c,pid).json()
    q=c.post('/api/projects',json={'name':'他人方案','mode':'property'}).json()
    r=c.post(f"/api/projects/{q['id']}/property/decisions/{v['preview_id']}/apply",json={
        'confirmed':True,'expected_basis':v['basis'],'request_id':'cross'})
    assert r.status_code in (400,409)
    (repo/'student.txt').write_text('保留')
    apply(c,pid,v,expected=409)
    assert (repo/'student.txt').read_text()=='保留'
    (repo/'student.txt').unlink()
    apply(c,pid,v)
    git(repo,'add','--','tests/test_option_B.py')
    (repo/'student.txt').write_text('学生后续提交')
    git(repo,'add','--','student.txt')
    git(repo,'-c','user.name=Fixture','-c','user.email=f@invalid','commit','-m','增加学生后续内容')
    v=preview(c,pid,'C').json()
    apply(c,pid,v,key='later',expected=409)
    assert (repo/'student.txt').read_text()=='学生后续提交'


def test_database_rollback_restores_exact_dedicated_release(decision_case):
    c,p,factory,data=decision_case;v=preview(c,p['id']).json();before=commit(p['repository'],'HEAD')
    from intentflow_core.decisions import apply as apply_decision
    from apps.api.main import ROOT
    with pytest.raises(RuntimeError):
        with factory.begin() as s:
            apply_decision(Service(s,data,ROOT),p['id'],v['preview_id'],v['basis'],'rollback')
            raise RuntimeError('模拟提交前数据库故障')
    assert commit(p['repository'],'HEAD')==before
    assert not (Path(p['repository'])/'tests/test_option_B.py').exists()
    assert not git(p['repository'],'status','--porcelain').strip()
    apply(c,p['id'],v,key='retry')


def test_rollback_never_resets_later_student_commit(decision_case):
    c,p,factory,data=decision_case;v=preview(c,p['id']).json();repo=Path(p['repository'])
    from intentflow_core.decisions import apply as apply_decision
    from apps.api.main import ROOT
    with pytest.raises(RuntimeError):
        with factory.begin() as s:
            apply_decision(Service(s,data,ROOT),p['id'],v['preview_id'],v['basis'],'rollback-later')
            (repo/'student.txt').write_text('保存后续工作')
            git(repo,'add','--','student.txt')
            git(repo,'-c','user.name=Fixture','-c','user.email=f@invalid','commit','-m','增加后续工作')
            saved=commit(repo,'HEAD')
            raise RuntimeError('模拟中断')
    assert commit(repo,'HEAD')==saved
    assert (repo/'.git/intentflow-decision.json').is_file()
    assert c.get(f"/api/projects/{p['id']}/property").status_code==409


def test_other_request_cannot_recover_an_inflight_release(decision_case):
    c,p,factory,data=decision_case;v=preview(c,p['id']).json();repo=Path(p['repository'])
    from intentflow_core.decisions import apply as apply_decision
    from apps.api.main import ROOT
    with factory.begin() as s:
        apply_decision(Service(s,data,ROOT),p['id'],v['preview_id'],v['basis'],'inflight')
        published=commit(repo,'HEAD')
        assert c.get(f"/api/projects/{p['id']}/property").status_code==409
        assert commit(repo,'HEAD')==published
        assert (repo/'tests/test_option_B.py').is_file()
    assert c.get(f"/api/projects/{p['id']}/property").json()['contract']['option_id']=='B'


def test_old_candidates_become_stale_and_validity_is_explained(decision_case):
    c,p,_,_=decision_case;pid=p['id']
    apply(c,pid,preview(c,pid,'A').json())
    r=c.post(f'/api/projects/{pid}/workflow/project-context/runs',json={'mode':'manual'})
    assert r.status_code==201,r.text
    run=r.json()
    skills=c.get('/api/skills').json();checks=next(x['checklist'] for x in skills if x['id']==run['skill_id'])
    body={'decision':'accept','output':run['suggestion'],'checklist':[True]*len(checks)}
    assert c.post(f"/api/projects/{pid}/runs/{run['id']}/review",json=body).status_code==200
    old=c.get(f'/api/projects/{pid}/artifacts').json()
    apply(c,pid,preview(c,pid,'B').json(),key='new-choice')
    state=c.get(f'/api/projects/{pid}/property/decisions/validity').json()
    context=next(a for a in old if a['kind']=='Context')
    row=next(a for a in state['artifacts'] if a['id']==context['id'])
    assert row['state']=='RECONFIRM' and row['reason']
    history=c.get(f'/api/projects/{pid}/artifacts').json()
    assert next(a for a in history if a['id']==context['id'])['current_iteration'] is False
