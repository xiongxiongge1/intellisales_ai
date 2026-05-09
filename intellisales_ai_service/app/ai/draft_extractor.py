from app.ai.base import LLMClient


class DraftExtractor:
    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client
