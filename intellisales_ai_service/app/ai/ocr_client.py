from abc import ABC, abstractmethod


class OcrClient(ABC):
    @abstractmethod
    async def extract_text(self, image_bytes: bytes, filename: str) -> str:
        raise NotImplementedError
