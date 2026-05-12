import pytest

from app.ai.base import LLMCompletionRequest, LLMMessage
from app.ai.factory import create_llm_client
from app.core.config import LLMSettings


def test_create_qwen_client_uses_openai_compatible_protocol() -> None:
    settings = LLMSettings(
        provider="qwen",
        api_key="test-key",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen-plus",
        timeout_seconds=30,
    )

    client = create_llm_client(settings)

    assert client.provider_name == "qwen"
    assert client.model == "qwen-plus"
    assert client.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"


def test_create_llm_client_rejects_unknown_provider() -> None:
    settings = LLMSettings(
        provider="unknown",
        api_key="test-key",
        base_url="https://example.com/v1",
        model="test-model",
    )

    with pytest.raises(ValueError, match="Unsupported LLM provider"):
        create_llm_client(settings)


@pytest.mark.asyncio
async def test_openai_compatible_client_requires_api_key() -> None:
    settings = LLMSettings(
        provider="qwen",
        api_key="",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen-plus",
    )
    client = create_llm_client(settings)

    with pytest.raises(RuntimeError, match="LLM_API_KEY 未配置"):
        await client.complete(
            LLMCompletionRequest(messages=[LLMMessage(role="user", content="你好")])
        )
