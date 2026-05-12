from app.ai.asr.factory import create_asr_client
from app.ai.asr.mock_asr_client import MockAsrClient
from app.ai.asr.tencent_asr_client import (
    TencentAsrClient,
    detect_audio_container,
    transcode_webm_to_wav_bytes,
)
from app.core.config import TencentAsrSettings


def test_create_tencent_asr_client_from_settings() -> None:
    settings = TencentAsrSettings(provider="tencent", endpoint="asr.tencentcloudapi.com")

    client = create_asr_client(settings)

    assert isinstance(client, TencentAsrClient)
    assert client.settings.endpoint == "asr.tencentcloudapi.com"


def test_create_mock_asr_client_for_local_frontend_debugging() -> None:
    settings = TencentAsrSettings(provider="mock", mock_transcript="本地模拟语音识别文本")

    client = create_asr_client(settings)

    assert isinstance(client, MockAsrClient)
    assert client.transcribe_file("unused.m4a", "m4a") == "本地模拟语音识别文本"


def test_detect_wechat_devtools_webm_container() -> None:
    webm_header = bytes.fromhex("1A45DFA39F4286810142F7810142F28104")

    assert detect_audio_container(webm_header) == "webm"


def test_transcode_missing_file_reports_clear_error(tmp_path) -> None:
    missing_file = tmp_path / "missing.webm"

    try:
        transcode_webm_to_wav_bytes(missing_file)
    except RuntimeError as exc:
        assert "录音转码失败" in str(exc)
