import httpx
import pytest
from sqlalchemy import select
from fastapi.testclient import TestClient

from apps.api.main import create_app
from intentflow_core.models import Project
from adapters.llm.secrets import SecretStore


@pytest.fixture
def configured(tmp_path):
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={'choices':[{'message':{'content':'{"connection":"ok"}'}}]})
    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        app = create_app(data_root=tmp_path, provider_client=transport)
        with TestClient(app) as client:
            p = client.post('/api/projects',json={'name':'隔离设置'}).json()
            yield client, p, calls, app, tmp_path


def test_custom_endpoint_reuse_is_bound_to_project_provider_and_address(configured):
    client, project, calls, app, root = configured
    url=f"/api/projects/{project['id']}/ai"
    body={'enabled':True,'provider':'openai_compatible','endpoint':'https://remote.invalid/v1','model':'custom'}
    assert client.put(url,json={**body,'api_key':'fake-key-one'}).status_code == 200
    assert calls == []
    summary=client.get(url).json()
    assert summary['endpoint']=='https://remote.invalid/v1/chat/completions'
    assert summary['has_key']
    assert 'credential_ref' not in str(summary)
    assert client.put(url,json={**body,'model':'changed'}).status_code==200
    changed={**body,'endpoint':'https://other.invalid/v1'}
    assert client.put(url,json=changed).status_code==400
    assert client.post(url+'/test',json={k:v for k,v in changed.items() if k!='enabled'}).status_code==400
    assert calls==[]
    assert client.post(url+'/test',json={k:v for k,v in body.items() if k!='enabled'}).status_code==200
    assert calls[-1].headers['authorization']=='Bearer fake-key-one'
    assert client.get(url).json()['model']=='changed'
    other=client.post('/api/projects',json={'name':'另一个项目'}).json()
    assert client.post(f"/api/projects/{other['id']}/ai/test",json={k:v for k,v in body.items() if k!='enabled'}).status_code==400
    assert len(calls)==1


def test_connection_input_is_temporary_and_missing_saved_key_is_rejected(configured):
    client, project, calls, _, root = configured
    url=f"/api/projects/{project['id']}/ai"
    settings={'enabled':True,'provider':'bigmodel','model':'saved'}
    assert client.put(url,json={**settings,'api_key':'saved-test-key'}).status_code==200
    artifacts=client.get(f"/api/projects/{project['id']}/artifacts").json()
    assert client.post(url+'/test',json={'provider':'bigmodel','model':'temporary','api_key':'temporary-key'}).status_code==200
    assert calls[-1].headers['authorization']=='Bearer temporary-key'
    assert client.get(url).json()['model']=='saved'
    assert client.get(f"/api/projects/{project['id']}/artifacts").json()==artifacts
    for path in (root/'.intentflow-secrets').glob('*.key'):
        path.unlink()
    assert client.get(url).json()['has_key'] is False
    assert client.post(url+'/test',json={'provider':'bigmodel','model':'saved'}).status_code==400
    assert len(calls)==1


@pytest.mark.parametrize('endpoint',['http://localhost/v1','http://LOCALHOST./v1','http://127.2.3.4/v1','http://[::1]/v1'])
def test_loopback_is_rejected_before_transport(configured,endpoint):
    client, project, calls, _, _ = configured
    payload={'provider':'openai_compatible','model':'test','endpoint':endpoint,'api_key':'fake-key'}
    for url in ['/api/ai/test',f"/api/projects/{project['id']}/ai/test"]:
        assert client.post(url,json=payload).status_code==400
    assert client.put(f"/api/projects/{project['id']}/ai",json={**payload,'enabled':True}).status_code==400
    assert calls==[]


def test_missing_key_short_key_and_missing_project(configured):
    client, project, calls, _, _ = configured
    url=f"/api/projects/{project['id']}/ai"
    body={'enabled':True,'provider':'bigmodel','model':'test'}
    for key in ['', 'short']:
        assert client.put(url,json={**body,'api_key':key}).status_code==400
    assert client.get('/api/projects/missing/ai').status_code in (400,404)
    assert calls==[]


def test_legacy_loopback_can_be_read_and_paused_without_losing_details(configured):
    client, project, calls, app, root = configured
    from sqlalchemy.orm import Session
    store=SecretStore(root/'.intentflow-secrets')
    ref=store.put('legacy-test-key')
    old={'enabled':True,'provider':'openai_compatible','model':'legacy','endpoint':'http://localhost:11434/v1','credential_ref':ref}
    with Session(app.state.engine) as session:
        p=session.get(Project,project['id']);p.details={**p.details,'ai':old,'test_preserved':{'round':4}};session.commit()
    url=f"/api/projects/{project['id']}/ai"
    assert client.get(url).json()['endpoint']==old['endpoint']
    assert client.put(url,json={**{k:v for k,v in old.items() if k!='credential_ref'},'enabled':False}).status_code==200
    with Session(app.state.engine) as session:
        details=session.get(Project,project['id']).details
        assert details['ai']['credential_ref']==ref
        assert details['test_preserved']=={'round':4}
    assert client.put(url,json={k:v for k,v in old.items() if k!='credential_ref'}).status_code==400
    assert client.post(url+'/test',json={k:v for k,v in old.items() if k not in ('enabled','credential_ref')}).status_code==400
    assert calls==[]


def test_failed_commit_discards_only_new_secret(configured,monkeypatch):
    client, project, _, app, root=configured
    url=f"/api/projects/{project['id']}/ai"
    body={'enabled':True,'provider':'bigmodel','model':'test','api_key':'original-key'}
    assert client.put(url,json=body).status_code==200
    original=set((root/'.intentflow-secrets').glob('*.key'))
    from sqlalchemy import event
    def reject(*args):
        raise ValueError('forced commit failure')
    event.listen(app.state.engine,'commit',reject)
    try:
        assert client.put(url,json={**body,'api_key':'replacement-key'}).status_code==400
    finally:
        event.remove(app.state.engine,'commit',reject)
    assert set((root/'.intentflow-secrets').glob('*.key'))==original
    assert client.get(url).json()['has_key']


def test_secret_discard_rejects_invalid_reference(tmp_path):
    store=SecretStore(tmp_path)
    ref=store.put('fake-key')
    with pytest.raises(ValueError):
        store.discard('../escape')
    store.discard(ref)
    assert not (tmp_path/(ref+'.key')).exists()


@pytest.mark.parametrize('changes',[{'enabled':None},{'extra_field':'unexpected'},{'enabled':'invalid'}])
def test_validation_errors_never_echo_plaintext_credentials(configured,changes):
    client,project,_,_,_=configured
    key='validation-secret-must-not-echo'
    body={'enabled':True,'provider':'bigmodel','model':'test','api_key':key,**changes}
    if changes.get('enabled',True) is None:
        del body['enabled']
    response=client.put(f"/api/projects/{project['id']}/ai",json=body)
    assert response.status_code==422
    assert key not in response.text
    assert all('input' not in item for item in response.json()['detail'])


def test_existing_project_can_configure_test_and_pause_ai(tmp_path):
    calls = []
    key = "test-key-used-only-by-mock-transport"

    def respond(request):
        calls.append(request.headers["Authorization"])
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"connection":"ok"}'}}]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        app = create_app(data_root=tmp_path / "isolated", provider_client=transport)
        with TestClient(app) as client:
            project = client.post("/api/projects", json={"name": "已有项目"}).json()
            other = client.post("/api/projects", json={"name": "独立项目"}).json()
            url = f"/api/projects/{project['id']}/ai"
            settings = {"enabled": True, "provider": "bigmodel", "model": "configured-model"}

            assert client.get(url).json()["enabled"] is False
            assert client.put(url, json=settings).status_code == 400
            saved = client.put(url, json={**settings, "api_key": key})
            assert saved.status_code == 200, saved.text
            assert saved.json() == {**settings, "has_key": True}
            assert key not in saved.text and "credential_ref" not in saved.text
            assert not calls

            assert client.post(url + "/test", json={"provider": "bigmodel", "model": settings["model"]}).status_code == 200
            assert calls == ["Bearer " + key]
            assert client.put(url, json={**settings, "provider": "siliconflow"}).status_code == 400
            assert client.put(url, json={**settings, "enabled": False}).json()["enabled"] is False
            assert client.put(url, json=settings).json() == saved.json()
            assert client.get(f"/api/projects/{other['id']}/ai").json()["has_key"] is False
