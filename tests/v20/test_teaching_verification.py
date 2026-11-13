"""Final commit, semantic core changes and learner-test execution are enforced."""
from pathlib import Path
from adapters.git import git
from test_code_candidates import client,project,prepare,post


def commit_fixture(repo,message):
    git(repo,'add','--','round1_tasks.py','learner_tests')
    git(repo,'-c','user.name=Fixture','-c','user.email=fixture@invalid','commit','-m',message)


def test_baseline_and_comment_only_change_cannot_complete_implementation(client):
    p=project(client);pid=p['id'];change=prepare(client,pid)
    url=f"/api/projects/{pid}/property/changes/{change['id']}/finalize"
    post(client,url,{'confirmed':True,'final_commit':'HEAD'},400)
    repo=Path(p['repository']);path=repo/'round1_tasks.py';path.write_text(path.read_text(encoding='utf-8')+'\n# 注释不等于核心实现\n',encoding='utf-8')
    (repo/'learner_tests').mkdir();(repo/'learner_tests/__init__.py').write_text('')
    commit_fixture(repo,'修改案例说明注释')
    post(client,url,{'confirmed':True,'final_commit':'HEAD'})
    response=client.post(f"/api/projects/{pid}/changes/{change['id']}/verify",json={'execute_tests':True,'final_commit':'HEAD'})
    assert response.status_code==400 and '核心实现' in response.text


def test_new_learning_tests_execute_and_failure_is_retryable(client):
    p=project(client);pid=p['id'];change=prepare(client,pid);repo=Path(p['repository'])
    base=f'/api/projects/{pid}'
    preview=post(client,base+'/property/code/preview',{'mode':'reference'},201)
    post(client,base+f"/property/code/{preview['id']}/apply",{'confirmed':True})
    folder=repo/'learner_tests';folder.mkdir();(folder/'__init__.py').write_text('')
    path=folder/'test_extra.py';path.write_text('import unittest\nclass Extra(unittest.TestCase):\n def test_actual(self): self.assertEqual(1,2)\n')
    commit_fixture(repo,'增加失败的学习检查夹具')
    post(client,base+f"/property/changes/{change['id']}/finalize",{'confirmed':True})
    failure=post(client,base+f"/changes/{change['id']}/verify",{'execute_tests':True,'final_commit':'HEAD'})
    assert failure['data']['status']=='REJECT'
    assert any('learner_tests' in row['command'] and row['exit_code']!=0 for row in failure['data']['L4'])
    path.write_text(path.read_text().replace('1,2','1,1'));commit_fixture(repo,'修改学习检查夹具断言')
    post(client,base+f"/property/changes/{change['id']}/finalize",{'confirmed':True})
    passed=post(client,base+f"/changes/{change['id']}/verify",{'execute_tests':True,'final_commit':'HEAD'})
    assert passed['data']['status']=='PASS'
    assert any('learner_tests' in row['command'] and row['exit_code']==0 for row in passed['data']['L4'])
