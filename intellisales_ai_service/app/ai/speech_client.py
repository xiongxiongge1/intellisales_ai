from abc import ABC, abstractmethod


class SpeechClient(ABC):
    @abstractmethod
    async def transcribe(self, file_bytes: bytes, filename: str) -> str:
        raise NotImplementedError
