from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field


class LLMMessage(BaseModel):
    role: str
    content: str


class LLMCompletionRequest(BaseModel):
    messages: list[LLMMessage]
    temperature: float = 0
    response_format: dict[str, Any] | None = None
    tools: list[dict[str, Any]] = Field(default_factory=list)


class LLMCompletionResponse(BaseModel):
    content: str
    raw: dict[str, Any] = Field(default_factory=dict)


class LLMClient(ABC):
    provider_name: str
    model: str
    base_url: str

    @abstractmethod
    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        raise NotImplementedError
