from typing import Any

import httpx

from app.ai.base import LLMClient, LLMCompletionRequest, LLMCompletionResponse


class OpenAICompatibleLLMClient(LLMClient):
    """OpenAI-compatible 大模型客户端，可用于 Qwen 和常见中转站。"""

    def __init__(
        self,
        provider_name: str,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: int,
    ) -> None:
        self.provider_name = provider_name
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        """调用 chat/completions 接口并返回模型文本。"""
        if not self.api_key:
            raise RuntimeError("LLM_API_KEY 未配置，请在 .env 中填写大模型 API Key")

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
        }
        if request.response_format is not None:
            payload["response_format"] = request.response_format
        if request.tools:
            payload["tools"] = request.tools

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                response_text = exc.response.text
                raise RuntimeError(
                    f"大模型接口返回错误：status={status_code} body={response_text}"
                ) from exc
            except httpx.RequestError as exc:
                raise RuntimeError(f"大模型接口请求失败：{exc}") from exc

        body = response.json()

        content = body["choices"][0]["message"].get("content", "")
        return LLMCompletionResponse(content=content, raw=body)
