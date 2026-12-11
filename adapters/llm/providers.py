"""Configurable provider registry."""
from urllib.parse import urlsplit
import ipaddress

from .openai_compatible import OpenAICompatibleProvider
from .secrets import SecretStore

SILICONFLOW = {
    "id": "siliconflow",
    "name": "SiliconFlow",
    "endpoint": "https://api.siliconflow.cn/v1/chat/completions",
    # Current free choices are configuration defaults, not a permanent platform guarantee.
    "models": ["THUDM/GLM-4-9B-0414", "Qwen/Qwen3.5-4B"],
    "default_model": "THUDM/GLM-4-9B-0414",
}

BIGMODEL = {
    "id": "bigmodel",
    "name": "智谱 BigModel",
    "endpoint": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
    "models": ["glm-4-flash-250414", "glm-4-flashx-250414"],
    "default_model": "glm-4-flash-250414",
}

OPENAI_COMPATIBLE = {
    "id": "openai_compatible",
    "name": "自定义 OpenAI 兼容服务",
    "endpoint": "",
    "models": ["deepseek-chat", "gpt-4o-mini"],
    "default_model": "deepseek-chat",
    "custom_endpoint": True,
}

PROVIDERS = {provider["id"]: provider for provider in (BIGMODEL, SILICONFLOW, OPENAI_COMPATIBLE)}

def public_catalog():
    return [{key: value for key, value in provider.items() if key != "endpoint"}
            for provider in PROVIDERS.values()]


def validate_endpoint(provider_id, custom_endpoint=""):
    if provider_id not in PROVIDERS:
        raise ValueError("不支持此智能辅助服务商")
    if provider_id != OPENAI_COMPATIBLE["id"]:
        return PROVIDERS[provider_id]["endpoint"]
    if any(ord(char) < 32 or ord(char) == 127 or char == "\\" for char in custom_endpoint):
        raise ValueError("服务地址包含无效字符")
    try:
        endpoint = urlsplit(custom_endpoint.strip())
        port = endpoint.port
    except ValueError:
        raise ValueError("服务地址格式无效") from None
    if (endpoint.scheme not in {"http", "https"} or not endpoint.hostname
            or any(char.isspace() for char in endpoint.netloc) or port == 0
            or endpoint.username is not None or endpoint.password is not None
            or endpoint.query or endpoint.fragment):
        raise ValueError("请输入有效的 HTTP 或 HTTPS 服务地址，地址中不能包含凭据、查询参数或片段")
    host = endpoint.hostname.lower().rstrip('.')
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if host == 'localhost' or (address and (address.is_loopback or
            (isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped and address.ipv4_mapped.is_loopback))):
        raise ValueError('不再支持本地模型连接，请改用远程服务地址并填写有效 API Key。')
    netloc = f'[{host}]' if ':' in host else host
    if port and port != (443 if endpoint.scheme == 'https' else 80):
        netloc += f':{port}'
    endpoint = endpoint._replace(netloc=netloc)
    path = endpoint.path.rstrip("/")
    if path.endswith("/v1"):
        path += "/chat/completions"
        return endpoint._replace(path=path).geturl()
    return endpoint.geturl()


def validate_api_key(provider_id, endpoint, api_key):
    key = api_key.strip()
    if any(ord(char) < 32 or ord(char) == 127 for char in key):
        raise ValueError("接口密钥包含无效字符")
    if len(key) < 8:
        raise ValueError("请填写至少 8 字符的有效接口密钥")
    return key


def validate_model(model):
    model = str(model).strip()
    if not model or len(model) > 200:
        raise ValueError("A configurable model_id is required")
    return model


def project_ai_settings(ai):
    if not ai or not ai.get("enabled"):
        return {"enabled": False}, ""
    provider_id = ai.get("provider", "bigmodel")
    endpoint = validate_endpoint(provider_id, ai.get("endpoint", ""))
    model = validate_model(ai.get("model", ""))
    key = validate_api_key(provider_id, endpoint, ai.get("api_key", ""))
    return {"enabled": True, "provider": provider_id, "model": model,
            "endpoint": endpoint if provider_id == OPENAI_COMPATIBLE["id"] else ""}, key


def build_project_ai_details(settings, key, data_root):
    if not settings["enabled"]:
        return settings
    store = SecretStore(data_root / ".intentflow-secrets") if key else None
    ref = store.put(key) if store else None
    return {**settings, "credential_ref": ref, "masked": store.masked(ref) if store else ""}

def create_provider(config, secret_store, client=None):
    provider_id = config.get("provider")
    endpoint = validate_endpoint(provider_id, config.get("endpoint", ""))
    model = validate_model(config.get("model", ""))
    ref = config.get("credential_ref")
    key = validate_api_key(provider_id, endpoint, secret_store.get(ref) if ref else "")
    return OpenAICompatibleProvider(provider_id, endpoint, model, key, client)
