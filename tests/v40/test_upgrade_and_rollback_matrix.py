"""Synthetic prior-version copies verify read compatibility and safe recovery."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from adapters.git import commit, git
from apps.api.main import ROOT, create_app
from intentflow_core.case_adapter import ADAPTER_REGISTRY
from intentflow_core.models import EngineeringDraft, LearningNote, Project, TeachingRound
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning


PROFILES = ('blank','3.3-A','3.3-B','3.3-C','frozen','3.2-fixed',
            'legacy-notebook','missing-citation','dirty','interrupted')


@pytest.mark.parametrize('profile', PROFILES)
def test_historical_copy_reopens_without_rewriting_original(tmp_path,profile):
    origin = tmp_path/'original'
    copied = tmp_path/'copy'
    old = create_app(data_root=origin)
    factory = sessionmaker(old.state.engine,expire_on_commit=False)
    with factory.begin() as session:
        service = Service(session,origin,ROOT)
        adapter = ADAPTER_REGISTRY['property-management']
        row = (service.create_project('空白旧项目') if profile=='blank'
               else adapter.create_case_project(service,'旧版教学项目','合成兼容样本',None,{}))
        pid = row.id
        base = Versioning(session).ensure(pid).baseline_id
        repo = Path(row.repository) if row.repository else None
        head = commit(repo,'HEAD') if repo else None
        details = {key:value for key,value in row.details.items()
                   if key not in {'case_id','adapter_id','case_version','case_round_bindings'}}
        if profile.startswith('3.3-'):
            option = profile[-1]
            details.update(teaching_round=3,decision_selection={'option_id':option},
                decision_contracts={str(n):adapter.compile_decision_contract(option,n) for n in (3,4)})
            for number in (1,2):
                session.get(TeachingRound,(pid,number)).status = 'COMPLETED'
            session.get(TeachingRound,(pid,3)).status = 'ACTIVE'
        if profile=='3.2-fixed':
            details.pop('decision_workflow',None)
            details.update(contract_version='property-contract-legacy')
        if profile=='frozen':
            details.update(teaching_round=4,teaching_round_status='COMPLETED')
            for number in range(1,5):
                item = session.get(TeachingRound,(pid,number))
                item.status = 'COMPLETED'
                item.snapshot = {'code_commit':head,'baseline_id':base,'artifact_ids':[]}
        if profile=='legacy-notebook':
            session.add(LearningNote(project_id=pid,stage='r1/project-context',revision=1,
                                     content={'attempt':'保留旧版学习草稿','citations':[]}))
            session.add(EngineeringDraft(id='legacy-grade',project_id=pid,baseline_id=base,
                kind='LEARNING_SUBMISSION',status='CONFIRMED',content={'round':1,'stage':'project-context',
                'answers':{'attempt':'旧版长度参考记录'},'citations':[], 'feedback':{'score':35}}))
        if profile=='missing-citation':
            session.add(EngineeringDraft(id='lost-citation',project_id=pid,baseline_id=base,
                kind='LEARNING_SUBMISSION_V2',status='CONFIRMED',content={'stage':'problem-evidence',
                    'basis':{'round_no':1},'citations':[{'source_type':'material','source_id':'lost'}]}))
        if profile=='dirty':
            session.get(TeachingRound,(pid,1)).status = 'COMPLETED'
            session.get(TeachingRound,(pid,1)).snapshot = {'code_commit':head,'baseline_id':base}
            (repo/'student-notes.md').write_bytes(b'local uncommitted change')
        if profile=='interrupted':
            session.add(EngineeringDraft(id='old-running',project_id=pid,baseline_id=base,
                kind='TEACHING_EVENT_RUN',status='RUNNING',content={'status':'RUNNING','instance_id':'lost-event',
                    'fixed_commit':head,'basis':{'round':4,'baseline_id':base}}))
        row.details = details
    old.state.engine.dispose()

    copied.mkdir()
    with closing(sqlite3.connect(origin/'intentflow.db')) as source, closing(sqlite3.connect(copied/'intentflow.db')) as target:
        source.backup(target)
    original_db = (origin/'intentflow.db').read_bytes()
    old_tree = git(repo,'status','--porcelain') if repo else ''
    if repo:
        copy_repo = copied/'repositories'/repo.name
        shutil.copytree(repo,copy_repo)
        with closing(sqlite3.connect(copied/'intentflow.db')) as target:
            target.execute('UPDATE projects SET repository=? WHERE id=?',(str(copy_repo),pid))
            target.commit()
    project_url = f'/api/projects/{pid}'
    snapshots = []
    for _ in range(2):
        fresh = create_app(data_root=copied)
        with TestClient(fresh) as client:
            project = next(value for value in client.get('/api/projects').json() if value['id']==pid)
            assert project['details'] == details
            response = client.get(project_url+'/timeline')
            assert response.status_code==200,response.text
            snapshots.append(response.json())
            if profile.startswith('3.3-'):
                state=client.get(project_url+'/property').json()
                assert state['contract']['option_id']==profile[-1]
            elif profile=='frozen':
                value=client.get(project_url+'/independent-tasks').json()
                assert value['eligible'] and value['expected_basis']['code_commit']==head
            elif profile=='3.2-fixed':
                assert not client.get(project_url+'/case').json()['contract']['strict']
            elif profile=='legacy-notebook':
                assert client.get(project_url+'/learning').json()[0]['content']['attempt']=='保留旧版学习草稿'
                history=client.get(project_url+'/learning/submissions/project-context').json()
                assert history[0]['content']['feedback']['score']==35
            elif profile=='missing-citation':
                assert any(node['source_object_id']=='lost-citation' and node['validity_state']=='MISSING_SOURCE'
                           for node in response.json()['nodes'])
            elif profile=='dirty':
                stopped=client.post(project_url+'/case/rounds/start-next',json={'expected_round':1,'confirmed':True})
                assert stopped.status_code==409,stopped.text
                assert (copy_repo/'student-notes.md').read_bytes()==b'local uncommitted change'
            elif profile=='interrupted':
                with sessionmaker(fresh.state.engine)() as session:
                    assert session.get(EngineeringDraft,'old-running').status=='INTERRUPTED'
        fresh.state.engine.dispose()
    assert snapshots[0]==snapshots[1]
    assert (origin/'intentflow.db').read_bytes()==original_db
    if repo:
        assert commit(repo,'HEAD')==head and git(repo,'status','--porcelain')==old_tree
        assert commit(copy_repo,'HEAD')==head and git(copy_repo,'status','--porcelain')==old_tree


def test_production_assets_contain_no_blind_case_ids_or_private_diagnosis():
    dist = ROOT/'apps/web/dist'
    if not (dist/'index.html').is_file():
        pytest.skip('build the production frontend before checking bundle contents')
    files = [file for file in dist.rglob('*') if file.suffix in {'.js','.json','.html'}]
    assert any(file.suffix=='.js' for file in files)
    markers = (b'HO-T',b'heldout.jsonl',b'author_secret',b'PROP-V1-',b'PROP-V2-',b'PROP-V3-',
               b'CAMP-V1-',b'CAMP-V2-',b'CAMP-V3-',b'SERVER_INTERNAL_ONLY_NEVER_EXPOSE')
    for file in files:
        output=file.read_bytes()
        for marker in markers:
            assert marker not in output,(file,marker)
