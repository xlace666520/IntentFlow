"""Provider configuration through the API and chat-completions transport."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app


CUSTOM = "openai_compatible"


@pytest.fixture
def api(tmp_path):
    requests = []

    def complete(request):
        requests.append(request)
        if request.url.host == "fallback.invalid" and "response_format" in json.loads(request.content):
            return httpx.Response(400, json={"error": "unsupported format"})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"connection":"ok"}'}}]})

    with httpx.Client(transport=httpx.MockTransport(complete)) as provider:
        with TestClient(create_app(data_root=tmp_path, provider_client=provider)) as client:
            yield client, requests


def test_public_catalog_lists_all_three_providers(api):
    client, _ = api
    catalog = {entry["id"]: entry for entry in client.get("/api/ai/providers").json()}
    assert set(catalog) == {"bigmodel", "siliconflow", CUSTOM}
    assert catalog[CUSTOM]["custom_endpoint"] is True
    assert "optional_api_key_on_loopback" not in catalog[CUSTOM]


def test_builtin_provider_ignores_custom_endpoint_override(api):
    client, requests = api
    response = client.post("/api/ai/test", json={
        "provider": "bigmodel", "endpoint": "https://unused.invalid/v1", "model": "model", "api_key": "test-only-key",
    })
    assert response.status_code == 200
    assert {request.url.host for request in requests} == {"open.bigmodel.cn"}


@pytest.mark.parametrize("endpoint", ["file:///tmp/model", "https:///v1", "http://user:pw@localhost/v1", "http://localhost\n/v1"])
def test_invalid_custom_endpoints_are_rejected(api, endpoint):
    client, requests = api
    response = client.post("/api/ai/test", json={"provider": CUSTOM, "endpoint": endpoint, "model": "model"})
    assert response.status_code == 400
    assert requests == []


def test_remote_requires_key_and_retries_without_response_format(api):
    client, requests = api
    payload = {"provider": CUSTOM, "model": "model"}
    assert client.post("/api/ai/test", json={**payload, "endpoint": "https://example.invalid/v1"}).status_code == 400
    response = client.post("/api/ai/test", json={**payload, "endpoint": "https://fallback.invalid/v1/", "api_key": "test-only-key"})
    assert response.status_code == 200
    assert len(requests) == 2
    assert {request.url.path for request in requests} == {"/v1/chat/completions"}
    assert all(request.headers["authorization"] == "Bearer test-only-key" for request in requests)
    assert "response_format" in json.loads(requests[0].content)
    assert "response_format" not in json.loads(requests[1].content)


@pytest.mark.parametrize("mode", ["blank", "property"])
@pytest.mark.parametrize("provider", ["siliconflow", CUSTOM])
def test_both_project_types_accept_both_providers(api, mode, provider):
    client, _ = api
    response = client.post("/api/projects", json={
        "name": "新项目", "mode": mode, "ai_enabled": True, "ai_provider": provider,
        "ai_model": "model", "ai_endpoint": "https://remote.invalid/v1",
        "api_key": "test-only-key",
    })
    assert response.status_code == 201, response.text
    assert response.json()["details"]["ai"]["provider"] == provider
    assert "test-only-key" not in response.text


def test_invalid_provider_settings_do_not_prepare_a_case_repository(api, tmp_path):
    client, _ = api
    response = client.post("/api/projects", json={
        "name": "无效模型配置", "mode": "case", "ai_enabled": True, "ai_provider": CUSTOM,
        "ai_model": "model", "ai_endpoint": "file:///tmp/model", "api_key": "test-only-key",
    })
    assert response.status_code == 400
    assert not list((tmp_path / "repositories").glob("*"))
    assert not list((tmp_path / ".intentflow-secrets").glob("*.key"))
