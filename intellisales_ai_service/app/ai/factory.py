from app.ai.base import LLMClient
from app.ai.providers.openai_compatible import OpenAICompatibleLLMClient
from app.core.config import LLMSettings

OPENAI_COMPATIBLE_PROVIDERS = {
    "qwen",
    "openai_compatible",
    "oneapi",
    "newapi",
    "siliconflow",
}


def create_llm_client(settings: LLMSettings) -> LLMClient:
    provider = settings.provider.strip().lower()
    if provider in OPENAI_COMPATIBLE_PROVIDERS:
        return OpenAICompatibleLLMClient(
            provider_name=provider,
            api_key=settings.api_key,
            base_url=settings.base_url.rstrip("/"),
            model=settings.model,
            timeout_seconds=settings.timeout_seconds,
            enable_thinking=settings.enable_thinking,
        )
    raise ValueError(f"Unsupported LLM provider: {settings.provider}")
