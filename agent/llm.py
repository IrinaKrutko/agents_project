import os
from openai import OpenAI

_client = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.environ.get("LLM_BASE_URL", "http://77.50.203.6/v1"),
            api_key=os.environ.get("LLM_API_KEY", ""),
        )
    return _client


def chat(messages: list[dict], tools: list[dict] | None = None):
    """Один вызов модели. Возвращает объект response."""
    client = get_client()
    kwargs = {
        "model": os.environ.get("LLM_MODEL", "qwen3.6-27b"),
        "messages": messages,
    }
    if tools:
        kwargs["tools"] = tools
    return client.chat.completions.create(**kwargs)
