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
        enable_thinking=False,
    )

    client = create_llm_client(settings)

    assert client.provider_name == "qwen"
    assert client.model == "qwen-plus"
    assert client.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    assert client.enable_thinking is False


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


@pytest.mark.asyncio
async def test_openai_compatible_client_sends_enable_thinking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Qwen 新模型可关闭 thinking，避免简单意图抽取被推理模式拖慢。"""

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "{\"action\":\"create_lead\"}"}}]}

    class FakeAsyncClient:
        captured_json: dict | None = None

        def __init__(self, timeout: int) -> None:
            self.timeout = timeout

        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

        async def post(self, url: str, headers: dict, json: dict) -> FakeResponse:
            _ = url, headers
            FakeAsyncClient.captured_json = json
            return FakeResponse()

    monkeypatch.setattr("app.ai.providers.openai_compatible.httpx.AsyncClient", FakeAsyncClient)

    settings = LLMSettings(
        provider="qwen",
        api_key="test-key",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen3.6-plus",
        enable_thinking=False,
    )
    client = create_llm_client(settings)

    await client.complete(
        LLMCompletionRequest(messages=[LLMMessage(role="user", content="新增线索")])
    )

    assert FakeAsyncClient.captured_json is not None
    assert FakeAsyncClient.captured_json["enable_thinking"] is False
