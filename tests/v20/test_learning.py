from tests.v20.test_foundation import client


def test_blank_project_supports_server_learning_guide_and_evidence_line_citation(client):
    pid = client.post('/api/projects', json={'name': '通用引导', 'mode': 'blank'}).json()['id']
    base = f'/api/projects/{pid}'
    evidence = client.post(base + '/evidence', json={'title': '访谈', 'type': 'Interview',
                                                    'content': '角色\n预约\n确认\n取消\n结束'}).json()
    result = client.get(base + '/learning/guide/problem-evidence')
    assert result.status_code == 200, result.text
    guide = result.json()
    assert guide['rubric_version'] == 'generic-se-evidence-1'
    item = next(item for item in guide['materials'] if item['id'] == evidence['id'])
    assert item['version'] == 'user-evidence-1'
    path = base + '/learning/submissions/problem-evidence'
    citation = {'id': item['id'], 'version': item['version'], 'line_from': 2, 'line_to': 3,
                'relation': 'SUPPORTS', 'reason': '材料中的动作支持对主要工作流程的判断。'}
    body = {'attempt': '先核对访谈所述的预约和确认。', 'reflection': '需要核对实际记录。'}
    submitted = client.post(path, json={**body, 'citations': [citation]})
    assert submitted.status_code == 201, submitted.text
    saved = submitted.json()
    assert saved['content']['citations'][0]['excerpt'] == '预约\n确认'
    assert client.post(path, json={**body, 'citations': [{**citation, 'line_to': 6}]}).status_code == 400
    assert client.get(path).json() == [saved]


def test_case_mode_project_loads_builtin_evidence_into_learning_guide(client):
    pid = client.post('/api/projects', json={'name': '示例引导', 'mode': 'case'}).json()['id']
    path = f'/api/projects/{pid}/learning/guide/problem-evidence'
    result = client.get(path)
    assert result.status_code == 200, result.text
    assert {'访谈记录', '运行日志'} <= {item['title'] for item in result.json()['materials']}


def test_generic_guide_does_not_reuse_legacy_positional_check_ids(client):
    pid = client.post('/api/projects', json={'name': '旧版自查', 'mode': 'blank'}).json()['id']
    base = f'/api/projects/{pid}/learning'
    old_id = 'software-change:1'
    saved = client.put(base + '/software-change', json={'revision': 0, 'content': {'checked': [old_id]}})
    assert saved.status_code == 200
    guide = client.get(base + '/guide/software-change').json()
    assert old_id not in {item['id'] for item in guide['notebook']['self_checks']}
    assert client.get(base).json()[0]['content']['checked'] == [old_id]


def test_learning_material_reader_preserves_lines_beyond_preview_and_project_scope(client):
    pid = client.post('/api/projects', json={'name': '长材料', 'mode': 'blank'}).json()['id']
    other = client.post('/api/projects', json={'name': '其他项目', 'mode': 'blank'}).json()['id']
    evidence = client.post(f'/api/projects/{pid}/evidence', json={'title': '观察', 'type': 'Interview',
                           'content': '长' * 730 + '\r\n后续可引用的一行'}).json()
    path = f'/learning/materials/{evidence["id"]}'
    result = client.get(f'/api/projects/{pid}{path}')
    assert result.status_code == 200
    assert result.json()['lines'][1] == '后续可引用的一行'
    assert client.get(f'/api/projects/{other}{path}').status_code == 404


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


def test_learning_note_accepts_and_restores_bounded_teaching_assessment(client):
    pid = client.post('/api/projects', json={'name': '带练记录', 'mode': 'blank'}).json()['id']
    attempt = {
        'score': 75, 'level': '基本完整',
        'dimensions': [{'name': '问题判断', 'score': 20, 'comment': '已经写明对象和边界。'}],
        'next': '补充一条可复现证据。', 'sourceHint': '核对访谈记录。',
        'referencePoints': ['指出主要使用者'], 'signature': '["判断","证据","反思",[]]',
        'submittedAt': '2026-09-18T10:00:00.000Z', 'number': 1,
    }
    content = {'attempt': '我的判断', 'evidence': '访谈记录', 'reflection': '继续验证',
               'checked': ['核对来源'], 'assessment': attempt, 'attempts': [attempt]}
    response = client.put(f'/api/projects/{pid}/learning/project-context',
                          json={'revision': 0, 'content': content})
    assert response.status_code == 200, response.text
    stored = client.get(f'/api/projects/{pid}/learning').json()[0]['content']
    assert stored == content
    invalid = {**content, 'attempts': [{**attempt, 'score': 101}]}
    assert client.put(f'/api/projects/{pid}/learning/problem-evidence',
                      json={'revision': 0, 'content': invalid}).status_code == 422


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
