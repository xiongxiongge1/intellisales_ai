import base64
import logging
import subprocess
import tempfile
from pathlib import Path

from app.core.config import TencentAsrSettings

logger = logging.getLogger("intellisales.asr")


def detect_audio_container(audio_bytes: bytes) -> str:
    """根据文件头粗略识别音频容器，主要用于发现开发者工具里的伪 mp3。"""
    if audio_bytes.startswith(b"\x1A\x45\xDF\xA3"):
        return "webm"
    if audio_bytes.startswith(b"ID3") or (
        len(audio_bytes) >= 2 and audio_bytes[0] == 0xFF and (audio_bytes[1] & 0xE0) == 0xE0
    ):
        return "mp3"
    if audio_bytes.startswith(b"RIFF") and audio_bytes[8:12] == b"WAVE":
        return "wav"
    if audio_bytes.startswith(b"OggS"):
        return "ogg-opus"
    return "unknown"


def transcode_webm_to_wav_bytes(source_path: Path) -> bytes:
    """把微信开发者工具生成的 WebM/Opus 录音转成腾讯云支持的 16k 单声道 wav。"""
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError(
            "当前后端缺少 imageio-ffmpeg，无法把微信开发者工具录音转成 wav。"
            "请在虚拟环境中安装依赖后重启服务。"
        ) from exc

    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="intellisales_asr_") as temp_dir:
        output_path = Path(temp_dir) / "voice.wav"
        command = [
            ffmpeg_path,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(source_path),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            str(output_path),
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(f"录音转码失败：{result.stderr.strip() or 'FFmpeg 未返回错误详情'}")
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise RuntimeError("录音转码失败：转换后的 wav 文件为空")
        wav_bytes = output_path.read_bytes()
        debug_wav_path = source_path.with_name(f"{source_path.stem}.asr.wav")
        debug_wav_path.write_bytes(wav_bytes)
        return wav_bytes


class TencentAsrClient:
    """腾讯云语音识别客户端，面向小程序短语音消息。

    小程序“按住说话”通常录制 60 秒以内的短音频，因此第一版
    集成腾讯云「一句话识别」接口。这里采用 SourceType=1，
    直接把音频内容转成 Base64 后放到 Data 字段里提交。
    """

    provider_name = "tencent"

    def __init__(self, settings: TencentAsrSettings) -> None:
        self.settings = settings

    def transcribe_file(self, file_path: str, audio_format: str) -> str:
        """识别一个本地音频文件，并返回腾讯云给出的纯文本结果。"""
        if not self.settings.secret_id or not self.settings.secret_key:
            raise RuntimeError("Tencent ASR credentials are not configured")

        audio_path = Path(file_path)
        audio_bytes, resolved_format = self._prepare_audio_for_tencent(audio_path, audio_format)

        # 放在方法内部导入，保证本地测试在没有安装腾讯云 SDK 时也能运行。
        from tencentcloud.asr.v20190614 import asr_client, models
        from tencentcloud.common import credential
        from tencentcloud.common.exception.tencent_cloud_sdk_exception import (
            TencentCloudSDKException,
        )
        from tencentcloud.common.profile.client_profile import ClientProfile
        from tencentcloud.common.profile.http_profile import HttpProfile

        audio_data = base64.b64encode(audio_bytes).decode("utf-8")

        cred = credential.Credential(self.settings.secret_id, self.settings.secret_key)
        http_profile = HttpProfile()
        http_profile.endpoint = self.settings.endpoint
        client_profile = ClientProfile()
        client_profile.httpProfile = http_profile

        client = asr_client.AsrClient(cred, self.settings.region, client_profile)
        request = models.SentenceRecognitionRequest()
        request.ProjectId = 0
        request.SubServiceType = 2
        request.EngSerViceType = self.settings.engine_model_type
        request.SourceType = 1
        request.VoiceFormat = resolved_format
        request.Data = audio_data
        request.DataLen = len(audio_bytes)

        try:
            response = client.SentenceRecognition(request)
        except TencentCloudSDKException as exc:
            raise RuntimeError(f"腾讯云 ASR 调用失败：{exc}") from exc

        return str(response.Result or "")

    def _prepare_audio_for_tencent(self, audio_path: Path, audio_format: str) -> tuple[bytes, str]:
        """把上传音频整理成腾讯云一句话识别可以接收的字节和格式。"""
        original_bytes = audio_path.read_bytes()
        container = detect_audio_container(original_bytes)
        if container == "webm":
            wav_bytes = transcode_webm_to_wav_bytes(audio_path)
            logger.info(
                "检测到 WebM/Opus 录音并已转码 audio_path=%s original_size=%s wav_size=%s "
                "resolved_format=wav debug_wav_path=%s",
                audio_path,
                len(original_bytes),
                len(wav_bytes),
                audio_path.with_name(f"{audio_path.stem}.asr.wav"),
            )
            return wav_bytes, "wav"
        logger.info(
            "音频无需转码 audio_path=%s container=%s size=%s resolved_format=%s",
            audio_path,
            container,
            len(original_bytes),
            audio_format or self.settings.voice_format,
        )
        return original_bytes, audio_format or self.settings.voice_format
