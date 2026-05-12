from typing import Protocol


class AsrClient(Protocol):
    """业务服务使用的语音识别统一接口。"""

    def transcribe_file(self, file_path: str, audio_format: str) -> str:
        """识别一个已上传音频文件，并返回纯文本结果。"""
        ...
