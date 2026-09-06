"""Configurable provider registry."""
from .openai_compatible import OpenAICompatibleProvider

SILICONFLOW = {
    "id": "siliconflow",
    "name": "SiliconFlow",
    "endpoint": "https://api.siliconflow.cn/v1/chat/completions",
    # Current free choices are configuration defaults, not a permanent platform guarantee.
    "models": ["THUDM/GLM-4-9B-0414", "Qwen/Qwen3.5-4B"],
    "default_model": "THUDM/GLM-4-9B-0414",
}

def public_catalog():
    return [{key: value for key, value in SILICONFLOW.items() if key != "endpoint"}]

def create_provider(config, secret_store, client=None):
    if config.get("provider") != "siliconflow":
        raise ValueError("Unsupported AI provider")
    model = str(config.get("model", "")).strip()
    if not model or len(model) > 200:
        raise ValueError("A configurable model_id is required")
    key = secret_store.get(config.get("credential_ref"))
    return OpenAICompatibleProvider("siliconflow", SILICONFLOW["endpoint"], model, key, client)
