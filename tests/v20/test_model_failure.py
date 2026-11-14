"""A failed model request must finish its run and release the deletion guard."""
import httpx
import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app


@pytest.mark.parametrize("failure", ["http429", "timeout", "invalid_json"])
def test_failed_generation_is_recorded_and_project_can_be_deleted(tmp_path, failure):
    calls = []

    def handler(request):
        calls.append(request)
        if failure == "http429":
            return httpx.Response(429, json={"error": {"message": "mock quota exceeded"}})
        if failure == "timeout":
            raise httpx.ReadTimeout("mock timeout", request=request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "invalid JSON"}}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as provider:
        app = create_app("sqlite:///" + (tmp_path / "test.sqlite").as_posix(), tmp_path / "data", provider)
        try:
            with TestClient(app) as client:
                created = client.post("/api/projects", json={
                    "name": "失败恢复测试", "description": "需要分析的项目",
                    "ai_enabled": True, "api_key": "mock-key-not-a-real-credential",
                })
                assert created.status_code == 201, created.text
                base = f"/api/projects/{created.json()['id']}"
                response = client.post(base + "/workflow/project-context/runs", json={"mode": "llm"})
                assert response.status_code == (400 if failure == "invalid_json" else 502), response.text
                assert isinstance(response.json()["detail"], str)
                runs = client.get(base + "/runs").json()
                assert len(runs) == 1
                assert runs[0]["status"] == "ERROR"
                assert runs[0]["inputs"]["generation_error"]
                assert "mock-key-not-a-real-credential" not in response.text
                assert len(calls) == (3 if failure == "invalid_json" else 1)
                assert client.delete(base).status_code == 200
        finally:
            app.state.engine.dispose()
