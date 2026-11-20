"""Read-only decision details follow the selected revision, including inherited rounds."""
from sqlalchemy import select,func,update
import pytest
from intentflow_core.models import Project,EngineeringDraft,TeachingRound,Artifact
from intentflow_core.service import Service
from intentflow_core import teaching
from apps.api.main import ROOT
from adapters.git import commit
from intentflow_core.versioning import Versioning
from tests.v20.test_decision_options import decision_case,preview
from tests.v20.test_decision_apply_recovery import apply


def test_property_exposes_saved_selected_reason_and_locatable_references(decision_case):
    c,p,factory,_=decision_case;pid=p['id'];path=f'/api/projects/{pid}/property'
    assert c.get(path).json()['decision_record'] is None
    v=preview(c,pid,'B').json();applied=apply(c,pid,v)
    with factory() as s:
        row=s.get(EngineeringDraft,applied['decision_revision_id'])
        expected_reason=row.content['reason'];expected_ref=row.content['evidence_refs'][0]
        count=s.scalar(select(func.count()).select_from(EngineeringDraft))
    code=commit(p['repository'],'HEAD')
    for _ in range(2):
        state=c.get(path).json();record=state['decision_record']
        assert record['id']==applied['decision_revision_id']
        assert record['option_id']=='B' and record['reason']==expected_reason
        assert record['applied_at']
        ref=record['evidence_refs'][0]
        assert all(ref[k]==expected_ref[k] for k in ('id','version','line_from','line_to'))
        assert ref['title'] and ref['origin']
    assert commit(p['repository'],'HEAD')==code
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(EngineeringDraft))==count
    # The newest selection must replace the old detail, without deleting its record.
    switched=apply(c,pid,preview(c,pid,'C').json(),key='switch-C')
    record=c.get(path).json()['decision_record']
    assert record['id']==switched['decision_revision_id'] and record['option_id']=='C'
    with factory() as s:
        assert s.get(EngineeringDraft,applied['decision_revision_id'])


def test_fourth_round_retains_third_round_decision_sources(decision_case):
    c,p,factory,data=decision_case;pid=p['id']
    applied=apply(c,pid,preview(c,pid,'C').json())
    before=c.get(f'/api/projects/{pid}/property').json()['decision_record']
    with factory.begin() as s:
        project=s.get(Project,pid)
        project.details={**project.details,'teaching_round':4}
        s.get(TeachingRound,(pid,3)).status='COMPLETED'
        s.get(TeachingRound,(pid,4)).status='ACTIVE'
        teaching.load_materials(Service(s,data,ROOT),pid,4)
    state=c.get(f'/api/projects/{pid}/property').json()
    assert state['round']==4
    assert state['decision_record']==before
    assert state['decision_record']['id']==applied['decision_revision_id']
    assert all('round-03/' in ref['origin'] or 'decisions/' in ref['origin'] for ref in before['evidence_refs'])


def test_missing_or_foreign_record_never_displays_another_projects_reason(decision_case):
    c,p,factory,_=decision_case;pid=p['id']
    apply(c,pid,preview(c,pid,'B').json())
    foreign=c.post('/api/projects',json={'name':'另一个项目','mode':'property'}).json()
    with factory.begin() as s:
        s.add(EngineeringDraft(id='foreign-decision',project_id=foreign['id'],baseline_id=Versioning(s).ensure(foreign['id']).baseline_id,kind='DECISION_APPLIED',
            content={'option_id':'C','reason':'不应泄露的另一个项目理由'}))
    for record_id in ('foreign-decision','missing-decision'):
        with factory.begin() as s:
            project=s.get(Project,pid)
            project.details={**project.details,'decision_selection':{
                **project.details['decision_selection'],'decision_revision_id':record_id}}
        response=c.get(f'/api/projects/{pid}/property')
        assert response.status_code==200,response.text
        assert response.json()['decision_record'] is None
        assert '不应泄露' not in response.text


@pytest.mark.parametrize('refs',[None,[{'version':'v1'}],[None]])
def test_incomplete_historical_references_do_not_break_saved_reason(decision_case,refs):
    c,p,factory,_=decision_case;pid=p['id']
    result=apply(c,pid,preview(c,pid,'B').json())
    with factory.begin() as s:
        row=s.get(EngineeringDraft,result['decision_revision_id']);reason=row.content['reason']
        # Simulate an older/incomplete imported record in this disposable database.
        s.execute(update(EngineeringDraft).where(EngineeringDraft.id==row.id).values(content={**row.content,'evidence_refs':refs}))
    response=c.get(f'/api/projects/{pid}/property')
    assert response.status_code==200,response.text
    record=response.json()['decision_record']
    assert record['reason']==reason
    assert isinstance(record['evidence_refs'],list)
    assert all(ref.get('source_status')=='INCOMPLETE' for ref in record['evidence_refs'])


def test_foreign_material_reference_is_redacted_but_missing_local_snapshot_is_preserved(decision_case):
    c,p,factory,_=decision_case;pid=p['id']
    result=apply(c,pid,preview(c,pid,'B').json())
    foreign=c.post('/api/projects',json={'name':'另一个材料项目','mode':'property'}).json()
    with factory.begin() as s:
        a=s.scalar(select(Artifact).where(Artifact.project_id==foreign['id'],Artifact.kind=='Evidence'))
        row=s.get(EngineeringDraft,result['decision_revision_id'])
        refs=[{'id':a.id,'version':'v1','line_from':1,'line_to':1,'excerpt':'SECRET_FOREIGN_EXCERPT','material_hash':'FOREIGN_HASH'},
              {'id':'deleted-local-source','version':'saved-v1','line_from':5,'line_to':5,'excerpt':'当时本项目保存的引用快照'}]
        s.execute(update(EngineeringDraft).where(EngineeringDraft.id==row.id).values(content={**row.content,'evidence_refs':refs}))
    response=c.get(f'/api/projects/{pid}/property')
    assert response.status_code==200,response.text
    refs=response.json()['decision_record']['evidence_refs']
    assert refs[0]['source_status']=='FOREIGN'
    assert 'SECRET_FOREIGN_EXCERPT' not in response.text and 'FOREIGN_HASH' not in response.text
    assert refs[1]['source_status']=='MISSING' and refs[1]['excerpt']=='当时本项目保存的引用快照'
