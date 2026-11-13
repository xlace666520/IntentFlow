"""The shipped starter stays unsolved; isolated fixtures implement each round."""
from pathlib import Path
import shutil
import subprocess
import sys
import json
import pytest
from fastapi.testclient import TestClient
from apps.api.main import create_app, ROOT


def copy_starter(tmp_path):
    target=tmp_path/'student'
    shutil.copytree(ROOT/'examples/property-management',target,ignore=shutil.ignore_patterns('case-materials','__pycache__','*.pyc'))
    return target


def implement_fixture(repo,number):
    source=ROOT/'intentflow_core/reference_solutions'/f'round-{number:02}'
    for p in source.rglob('*.py'):
        q=repo/p.relative_to(source);q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)


def run_official(repo):
    return subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-v'],cwd=repo,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=40)


def test_starter_is_unsolved_then_actual_fixture_passes(tmp_path):
    repo=copy_starter(tmp_path)
    red=run_official(repo)
    assert red.returncode!=0 and 'NotImplementedError' in red.stderr
    assert not (repo/'tests/test_round02.py').exists()
    assert not (repo/'case-materials').exists()
    implement_fixture(repo,1)
    green=run_official(repo)
    assert green.returncode==0,green.stdout+green.stderr
    demo=subprocess.run([sys.executable,'-X','utf8','-B','run_demo.py'],cwd=repo,capture_output=True,text=True,encoding='utf-8',timeout=20)
    assert demo.returncode==0,demo.stderr
    assert '"persistence_ok": 1' in demo.stdout


def test_new_project_only_releases_initial_materials(tmp_path):
    app=create_app(data_root=tmp_path/'data')
    try:
        with TestClient(app) as client:
            response=client.post('/api/projects',json={'name':'首轮案例','mode':'property'})
            assert response.status_code==201,response.text
            value=response.json();repo=Path(value['repository']);pid=value['id']
            assert value['details']['teaching_round']==1
            assert value['details']['contract_version']=='property-contract-3'
            assert 'NotImplementedError' in (repo/'round1_tasks.py').read_text(encoding='utf-8')
            assert not (repo/'case-materials').exists()
            assert len(client.get(f'/api/projects/{pid}/teaching/materials/1').json())==8
            assert client.get(f'/api/projects/{pid}/teaching/materials/2').status_code==409
    finally:app.state.engine.dispose()


@pytest.mark.parametrize('number',[2,3,4])
def test_each_round_fails_before_increment_and_passes_after(tmp_path,number):
    repo=copy_starter(tmp_path);implement_fixture(repo,1)
    for n in range(2,number+1):
        shutil.copyfile(ROOT/'intentflow_core/teaching_tests'/f'test_round{n:02}.py',repo/'tests'/f'test_round{n:02}.py')
        red=run_official(repo)
        assert red.returncode!=0,'New round must have an unimplemented increment'
        implement_fixture(repo,n)
        green=run_official(repo)
        assert green.returncode==0,green.stdout+green.stderr


@pytest.mark.parametrize('number',[1,2,3,4])
def test_runner_restores_actual_round_state(tmp_path,number):
    repo=copy_starter(tmp_path)
    for n in range(1,number+1):implement_fixture(repo,n)
    shutil.copyfile(ROOT/'intentflow_core/teaching_runner.py',repo/'__teaching_run.py')
    result=subprocess.run([sys.executable,'-X','utf8','-B','__teaching_run.py',str(number)],cwd=repo,capture_output=True,text=True,encoding='utf-8',timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
    output=json.loads(result.stdout)
    assert output['round']==number and output['persistence_scope']=='current_round_state'
    assert output['round_checks']['round_state_roundtrip']
    if number>=3:assert output['round_checks']['contact_permissions_types_endpoints']
    if number==4:
        assert output['round_checks']['legacy_roundtrip']
        assert output['round_checks']['cancellation_repair_history']
        assert output['round_checks']['damaged_data_preserved_and_backup_restored']
