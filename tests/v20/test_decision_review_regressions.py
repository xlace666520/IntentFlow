"""Review findings reproduced with controlled real Git/database interleavings."""
from pathlib import Path
from adapters.git import git,commit
from intentflow_core.models import Artifact,Baseline,SkillRun,TeachingRound,Project,uid
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning
from apps.api.main import ROOT
from tests.v20.test_decision_options import decision_case,preview
import pytest


def test_student_commit_between_preview_check_and_publication_is_not_adopted(decision_case,monkeypatch):
    c,p,_,_=decision_case;v=preview(c,p['id']).json();repo=Path(p['repository'])
    import intentflow_core.decision_release as release
    original=release.publish
    saved=[]
    def race(*args,**kwargs):
        (repo/'student.txt').write_text('保留学生提交')
        git(repo,'add','--','student.txt')
        git(repo,'-c','user.name=Fixture','-c','user.email=f@invalid','commit','-m','增加学生提交')
        saved.append(commit(repo,'HEAD'))
        return original(*args,**kwargs)
    monkeypatch.setattr(release,'publish',race)
    r=c.post(f"/api/projects/{p['id']}/property/decisions/{v['preview_id']}/apply",json={'confirmed':True,'expected_basis':v['basis'],'request_id':'race'})
    assert r.status_code==409,r.text
    assert commit(repo,'HEAD')==saved[0]
    assert not (repo/'tests/test_option_B.py').exists()


def test_student_staging_is_never_included_in_a_resource_commit(decision_case,monkeypatch):
    c,p,_,_=decision_case;v=preview(c,p['id']).json();repo=Path(p['repository']);before=commit(repo,'HEAD')
    import intentflow_core.decision_release as release
    original=release.publish
    def race(*args,**kwargs):
        (repo/'student.txt').write_text('保留学生暂存')
        git(repo,'add','--','student.txt')
        return original(*args,**kwargs)
    monkeypatch.setattr(release,'publish',race)
    r=c.post(f"/api/projects/{p['id']}/property/decisions/{v['preview_id']}/apply",json={'confirmed':True,'expected_basis':v['basis'],'request_id':'staged'})
    assert r.status_code==409,r.text
    assert commit(repo,'HEAD')==before
    assert git(repo,'diff','--cached','--name-only').strip()=='student.txt'
    assert (repo/'student.txt').read_text()=='保留学生暂存'


def test_fork_preserves_distinct_frozen_bases_and_resolvable_skill_origins(decision_case):
    c,p,factory,data=decision_case;pid=p['id']
    with factory.begin() as s:
        svc=Service(s,data,ROOT);project=s.get(Project,pid);v=Versioning(s)
        for n in (1,2):
            project.details={**project.details,'teaching_round':n}
            row=s.get(TeachingRound,(pid,n));row.status='ACTIVE'
            if n==2:v.confirm(pid,v.ensure(pid).baseline_id,[],'第二轮夹具基线',code_commit=commit(p['repository'],'HEAD'))
            run=SkillRun(project_id=pid,skill_id='project-understanding',version='1',mode='manual',status='ACCEPTED',sources=[],
                inputs={'project_context':{'project':{'details':{'teaching_round':n}},'version_basis':{'baseline_id':v.ensure(pid).baseline_id,'iteration_id':v.ensure(pid).iteration_id}}},suggestion={})
            s.add(run);s.flush()
            a=svc.put(pid,'Context',f'第{n}轮夹具理解',{'skill_run':run.id},workflow_step='project-context')
            run.result_ids=[a.id]
            row.status='COMPLETED';row.snapshot={'code_commit':commit(p['repository'],'HEAD'),'baseline_id':v.ensure(pid).baseline_id,'artifact_ids':[a.id]}
        project.details={**project.details,'teaching_round':3}
    r=c.post(f'/api/projects/{pid}/property/decisions/fork',json={'confirmed':True,'name':'追溯副本'})
    assert r.status_code==201,r.text
    bid=r.json()['id']
    records=[c.get(f'/api/projects/{bid}/teaching/rounds/{n}').json() for n in (1,2)]
    assert records[0]['round']['snapshot']['baseline_id']!=records[1]['round']['snapshot']['baseline_id']
    with factory() as s:
        for record in records:
            baseline=s.get(Baseline,record['round']['snapshot']['baseline_id'])
            assert baseline.project_id==bid
            for a in record['artifacts']:
                run=s.get(SkillRun,a['data']['skill_run'])
                assert run is not None and run.project_id==bid
                assert run.result_ids==[a['id']]


def test_recovery_resumes_after_reference_was_restored(decision_case,monkeypatch):
    c,p,factory,data=decision_case;v=preview(c,p['id']).json();repo=Path(p['repository']);before=commit(repo,'HEAD')
    import intentflow_core.decision_release as release
    from intentflow_core.decisions import apply
    original=release.git;fired=[]
    def interrupted(root,*args):
        result=original(root,*args)
        if args[0]=='update-ref' and len(args)>2 and args[2]==before and not fired:
            fired.append(True);raise RuntimeError('模拟回退ref之后进程退出')
        return result
    monkeypatch.setattr(release,'git',interrupted)
    with pytest.raises(RuntimeError):
        with factory.begin() as s:
            apply(Service(s,data,ROOT),p['id'],v['preview_id'],v['basis'],'recover-crash')
            raise RuntimeError('模拟数据库回滚')
    assert fired
    monkeypatch.setattr(release,'git',original)
    r=c.get(f"/api/projects/{p['id']}/property")
    assert r.status_code==200,r.text
    assert commit(repo,'HEAD')==before
    assert not (repo/'tests/test_option_B.py').exists()
    assert not git(repo,'status','--porcelain').strip()


def test_evidence_added_between_basis_read_and_claim_makes_preview_stale(decision_case,monkeypatch):
    c,p,factory,data=decision_case;v=preview(c,p['id']).json()
    import intentflow_core.decisions as decisions
    original=decisions.basis;fired=[]
    def changed(svc,pid):
        result=original(svc,pid)
        if not fired:
            fired.append(True)
            with factory.begin() as s:
                Service(s,data,ROOT).put(pid,'Evidence','并发新增观察',{'type':'Document','content':'新增事实需要重新审阅。'})
        return result
    monkeypatch.setattr(decisions,'basis',changed)
    r=c.post(f"/api/projects/{p['id']}/property/decisions/{v['preview_id']}/apply",json={'confirmed':True,'expected_basis':v['basis'],'request_id':'new-evidence'})
    assert r.status_code==409,r.text
    assert any(a['title']=='并发新增观察' for a in c.get(f"/api/projects/{p['id']}/artifacts").json())


def test_student_uploaded_current_observation_can_be_cited(decision_case):
    c,p,_,_=decision_case;base=f"/api/projects/{p['id']}"
    r=c.post(base+'/evidence',json={'title':'我的当前轮观察','type':'Document','content':'联系安排修改后需要核对旧约定。'})
    assert r.status_code==201,r.text
    options=c.get(base+'/property/decisions/options').json()
    ref=next(a for a in options['materials'] if a['title']=='我的当前轮观察')
    r=c.post(base+'/property/decisions/preview',json={'option_id':'B','reason':'根据我记录的当前版本观察，需要检查并保留修改轨迹。',
        'expected_basis':options['basis'],'evidence_refs':[{'id':ref['id'],'version':ref['version'],'line_from':1,'line_to':1}]})
    assert r.status_code==201,r.text
    assert r.json()['evidence_refs'][0]['material_hash']==ref['hash']
