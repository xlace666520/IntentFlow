"""Persist student blanks/provenance, retain malformed commands, and scope samples."""
from intentflow_core.learning_samples import SAMPLES
from intentflow_core.case_contracts import STAGES, guide
from test_property_case import client, project, candidate, review, prototype


def test_server_draft_preserves_intentional_blanks_and_reference_snapshots(client):
    p=project(client);pid=p['id'];r=candidate(client,pid,'project-context')
    url=f"/api/projects/{pid}/runs/{r['id']}/draft"
    body={'revision':0,'fields':{'system_boundary':'学生自己的范围','workflow':''},
          'checks':[False]*3,'referenceValues':{'stakeholders':'居民\n客服'}}
    saved=client.put(url,json=body)
    assert saved.status_code==200,saved.text
    # The server never fills an omitted or intentionally empty field from suggestion.
    restored=client.get(url).json()
    assert restored['fields']==body['fields']
    assert restored['referenceValues']==body['referenceValues']
    legacy={**body,'revision':1};legacy.pop('referenceValues')
    result=client.put(url,json=legacy)
    assert result.status_code==200 and result.json()['referenceValues']=={}
    assert client.put(url,json=body).status_code==409
    stored=next(item for item in client.get(f'/api/projects/{pid}/runs').json() if item['id']==r['id'])
    assert stored['suggestion']==r['suggestion']


def test_malformed_commands_save_verbatim_with_line_numbers(client):
    pid=project(client)['id']
    for stage in ['project-context','problem-evidence']:review(client,pid,candidate(client,pid,stage))
    req=candidate(client,pid,'specification');prototype(client,pid,req);review(client,pid,req)
    design=candidate(client,pid,'engineering-intent')
    raw='["{python}","-m","unittest"]\n\npython test.py\n[1]'
    url=f"/api/projects/{pid}/runs/{design['id']}/draft"
    saved=client.put(url,json={'revision':0,'fields':{'preservation_tests':raw},'checks':[]})
    assert saved.status_code==200,saved.text
    assert client.get(url).json()['fields']['preservation_tests']==raw
    messages=[e['message'] for e in saved.json()['validation_errors'] if e['field']=='preservation_tests']
    assert any('第 3 行' in message for message in messages)
    assert any('第 4 行' in message for message in messages)


def test_32_samples_have_96_distinct_answers_and_exact_round_stage_context():
    answers=[]
    for number in range(1,5):
        assert set(SAMPLES[number])==set(STAGES)
        for stage in STAGES:
            lesson=guide(number,stage,[])['notebook']
            assert f'第{number}轮' in lesson['sample_notice']
            assert '不代表验收结果' in lesson['sample_notice']
            for answer in lesson['sample'].values():
                assert len(answer)>=45
                assert '本阶段作答重点' not in answer
                answers.append(answer)
    assert len(set(answers))==96
