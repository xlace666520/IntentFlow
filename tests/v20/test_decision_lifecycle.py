"""Branch end-to-end acceptance using one immutable second-round snapshot."""
import json
from pathlib import Path
from tests.v20.test_property_case import client,project,prepare,implement,finish,post,candidate,review
from tests.v20.test_decision_options import preview
from tests.v20.test_decision_apply_recovery import apply
from adapters.git import commit,git


def close(c,pid,n):
    return post(c,f'/api/projects/{pid}/property/rounds/close',{'confirmed':True,'expected_round':n,
        'summary':f'第{n}轮固定提交、分组测试和本轮状态保存恢复已记录；真实社区使用效果尚未观察。'})


def next_round(c,pid,n):
    return post(c,f'/api/projects/{pid}/property/rounds/start-next',{'confirmed':True,'expected_round':n})


def test_three_branches_from_one_second_round_snapshot(client,tmp_path):
    p=project(client);pid=p['id'];repo=Path(p['repository'])
    for n in (1,2):
        change=prepare(client,pid);implement(repo,n);finish(client,pid,change);close(client,pid,n)
        if n==1:next_round(client,pid,n)
    frozen=commit(repo,'HEAD');next_round(client,pid,2)
    # Branches B/C are created from the same actual round-2 snapshot, without student edits.
    projects={'A':p}
    for option in ('B','C'):
        projects[option]=post(client,f'/api/projects/{pid}/property/decisions/fork',{'confirmed':True,'name':f'方案{option}派生'},201)
        assert projects[option]['details']['fork_origin']['code_commit']==frozen
    results=[]
    for option,branch in projects.items():
        bid=branch['id'];base=f'/api/projects/{bid}';b_repo=Path(branch['repository'])
        v=preview(client,bid,option).json();selected=apply(client,bid,v,key='choose-'+option)
        for n in (3,4):
            change=prepare(client,bid)
            # Use the actual reviewable reference preview, explicit apply and its case commit.
            code=post(client,base+'/property/code/preview',{'mode':'reference'},201)
            post(client,base+f"/property/code/{code['id']}/apply",{'confirmed':True})
            runtime=finish(client,bid,change)
            assert runtime['data']['after']['option_id']==option
            closed=close(client,bid,n)
            assert closed['completion']['ready']
            results.append({'option':option,'round':n,'project_id':bid,'commit':commit(b_repo,'HEAD'),
                'contract_hash':runtime['data']['contract_hash'],'checks':closed['completion']['checks'],
                'round_checks':runtime['data']['after']['round_checks']})
            if n==3:next_round(client,bid,3)
        assert client.get(base+'/teaching/rounds/2').json()['round']['snapshot']['code_commit']==frozen
    (tmp_path/'decision-branch-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
