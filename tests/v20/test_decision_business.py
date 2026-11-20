"""Actual isolated student checkouts must implement the chosen branch."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
import pytest
from apps.api.main import ROOT
from tests.v20.test_property_rounds import copy_starter, implement_fixture, run_official


@pytest.mark.parametrize('option',['B','C'])
def test_exclusive_tests_fail_on_plain_a_then_pass_selected_solution(tmp_path,option):
    repo=copy_starter(tmp_path)
    for n in (1,2,3):
        implement_fixture(repo,n)
        if n>=2:shutil.copyfile(ROOT/'intentflow_core/teaching_tests'/f'test_round{n:02}.py',repo/'tests'/f'test_round{n:02}.py')
    shutil.copyfile(ROOT/'intentflow_core/teaching_tests'/f'test_option_{option}.py',repo/'tests'/f'test_option_{option}.py')
    red=run_official(repo)
    assert red.returncode!=0,'A alone must not satisfy the B/C branch'
    source=ROOT/'intentflow_core/reference_solutions'/f'option-{option}'/'round-03'
    assert source.is_dir(),'Chosen branch implementation is missing'
    for path in source.glob('*.py'):shutil.copyfile(path,repo/path.name)
    green=run_official(repo)
    assert green.returncode==0,green.stdout+green.stderr
    shutil.copyfile(ROOT/'intentflow_core/teaching_runner.py',repo/'__teaching_run.py')
    for n in (3,4):
        if n==4:
            implement_fixture(repo,4)
            for path in (source.parent/'round-04').glob('*.py'):shutil.copyfile(path,repo/path.name)
            shutil.copyfile(ROOT/'intentflow_core/teaching_tests/test_round04.py',repo/'tests/test_round04.py')
        result=subprocess.run([sys.executable,'-X','utf8','-B','__teaching_run.py',str(n),option],cwd=repo,capture_output=True,text=True,encoding='utf-8',timeout=30)
        assert result.returncode==0,result.stdout+result.stderr
        output=json.loads(result.stdout)
        assert output['option_id']==option
        assert output['round_checks']['decision_branch']
        assert output['round_checks']['round_state_roundtrip']
        assert run_official(repo).returncode==0


def test_c_runner_detects_loading_that_loses_active_overdue_results(tmp_path):
    repo=copy_starter(tmp_path)
    for n in (1,2,3):implement_fixture(repo,n)
    source=ROOT/'intentflow_core/reference_solutions/option-C/round-03'
    for path in source.glob('*.py'):shutil.copyfile(path,repo/path.name)
    path=repo/'maintenance.py';text=path.read_text(encoding='utf-8')
    text=text.replace('        self.state = deepcopy(state if state is not None else', '        self._was_loaded = state is not None\n        self.state = deepcopy(state if state is not None else')
    text=text.replace('    def overdue(self, actor, *, at):','    def overdue(self, actor, *, at):\n        if self._was_loaded:return []')
    path.write_text(text,encoding='utf-8')
    shutil.copyfile(ROOT/'intentflow_core/teaching_runner.py',repo/'__teaching_run.py')
    result=subprocess.run([sys.executable,'-X','utf8','-B','__teaching_run.py','3','C'],cwd=repo,capture_output=True,text=True,encoding='utf-8',timeout=30)
    assert result.returncode!=0,'Runner must detect active overdue state lost only after load'
