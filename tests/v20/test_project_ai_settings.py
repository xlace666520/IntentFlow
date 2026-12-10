import httpx
from fastapi.testclient import TestClient

from apps.api.main import create_app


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
