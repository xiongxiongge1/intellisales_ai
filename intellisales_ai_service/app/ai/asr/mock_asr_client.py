class MockAsrClient:
    """本地模拟语音识别客户端，用于没有云厂商密钥时调试前端。"""

    provider_name = "mock"

    def __init__(self, transcript: str) -> None:
        self.transcript = transcript

    def transcribe_file(self, file_path: str, audio_format: str) -> str:
        """返回配置好的模拟文本，同时保持与腾讯云 ASR 一致的方法形态。"""
        _ = file_path
        _ = audio_format
        return self.transcript
