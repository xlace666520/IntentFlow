from tests.v20.test_foundation import client


def test_learning_notes_are_persistent_scoped_and_not_engineering_evidence(client):
    first = client.post('/api/projects', json={'name': '学习项目甲', 'mode': 'blank'}).json()['id']
    second = client.post('/api/projects', json={'name': '学习项目乙', 'mode': 'blank'}).json()['id']
    base = f'/api/projects/{first}'
    before = client.get(base + '/artifacts').json()
    body = {'revision': 0, 'content': {'attempt': '只处理自己的报修', 'evidence': '访谈原文', 'reflection': '需要补充现场观察', 'checked': ['核对来源']}}
    saved = client.put(base + '/learning/project-context', json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()['revision'] == 1
    assert client.get(base + '/learning').json()[0]['content'] == body['content']
    assert client.get(f'/api/projects/{second}/learning').json() == []
    assert client.get(base + '/artifacts').json() == before


def test_learning_note_conflicts_do_not_overwrite_work(client):
    pid = client.post('/api/projects', json={'name': '冲突检查', 'mode': 'blank'}).json()['id']
    url = f'/api/projects/{pid}/learning/specification'
    assert client.put(url, json={'revision': 0, 'content': {'attempt': '第一份判断'}}).status_code == 200
    assert client.put(url, json={'revision': 0, 'content': {'attempt': '旧页面'}}).status_code == 409
    assert client.put(url, json={'revision': 1, 'content': {'attempt': '修订后的判断'}}).json()['revision'] == 2
    assert client.put(url, json={'revision': 1, 'content': {'attempt': '不应覆盖'}}).status_code == 409
    assert client.get(f'/api/projects/{pid}/learning').json()[0]['content']['attempt'] == '修订后的判断'


def test_learning_validates_project_stage_and_content(client):
    assert client.get('/api/projects/missing/learning').status_code == 404
    pid = client.post('/api/projects', json={'name': '输入检查', 'mode': 'blank'}).json()['id']
    base = f'/api/projects/{pid}/learning'
    assert client.put(base + '/unknown', json={'revision': 0, 'content': {}}).status_code == 422
    assert client.put(base + '/verification', json={'revision': 0, 'content': {'attempt': 'x' * 10001}}).status_code == 422
