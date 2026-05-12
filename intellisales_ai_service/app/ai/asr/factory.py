from app.ai.asr.base import AsrClient
from app.ai.asr.mock_asr_client import MockAsrClient
from app.ai.asr.tencent_asr_client import TencentAsrClient
from app.core.config import TencentAsrSettings


def create_asr_client(settings: TencentAsrSettings) -> AsrClient:
    """根据配置创建语音识别客户端。

    工厂函数保持轻量，后续接入阿里云、OpenAI 兼容 ASR、
    本地语音模型时，不需要改动 API 层和业务服务层。
    """
    if settings.provider == "tencent":
        return TencentAsrClient(settings)
    if settings.provider == "mock":
        return MockAsrClient(settings.mock_transcript)
    raise ValueError(f"Unsupported ASR provider: {settings.provider}")
