"""Each campus feedback finding stays bound to the registered material and scope."""
from tests.v36.test_case_packages_and_sandbox import local
from tests.v36.test_campus_four_rounds import create_campus


def test_campus_capacity_feedback_requires_rule_and_limitation_lines(local):
    client, _ = local
    project = create_campus(client)
    base = f'/api/projects/{project["id"]}/learning'
    topics = client.get(base+'/v2/topics').json()
    assert [item['topic_id'] for item in topics['topics']]==['CAMPUS_CAPACITY']
    guide = client.get(base+'/guide/problem-evidence').json()
    source = next(item for item in guide['materials'] if item['material_id']=='campus-round-01-03-rules')
    body = {'request_id':'campus-feedback-test','expected_basis':guide['submission_basis'],
            'answers':{'attempt':'满额拒绝新增报名。','evidence':'任务规则与证据边界。','reflection':'需在固定提交核对。'},
            'claims':[{'claim_id':'c1','answer_field':'attempt','text':'该教学活动规定满额拒绝新增报名。',
                       'topic_id':'CAMPUS_CAPACITY','topic_schema_version':topics['topic_schema_version'],
                       'conditions':[{'predicate_id':'rejects_when_full','value':True,'citation_ids':['rule']}]}],
            'citations':[{'citation_id':name,'claim_id':'c1','source_type':'material','source_id':source['id'],
                          'source_version':source['version'],'relation':relation,'line_from':line,'line_to':line,
                          'reason':'核对该行的具体活动约定与推论限制。'}
                         for name,relation,line in [('rule','SUPPORTS',6),('boundary','LIMITS',8)]]}
    response = client.post(base+'/v2/submissions/problem-evidence',json=body)
    assert response.status_code==201,response.text
    assert response.json()['feedback']['content']['items'][0]['verdict']=='SUPPORTED'
    body['request_id']='campus-feedback-missing'
    body['citations'].pop()
    response = client.post(base+'/v2/submissions/problem-evidence',json=body)
    assert response.status_code==201,response.text
    assert response.json()['feedback']['content']['items'][0]['verdict']=='INSUFFICIENT'
