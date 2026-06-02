"""
Author: JimZhang
Date: 2026-06-01 21:22:46
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 22:58:11
FilePath: /SoulX-LiveAct/server/services/asr_service.py
Description: ASR 服务，调用 OpenAI 兼容接口 (SenseVoiceSmall) 将音频转文本。
"""

import httpx
import os
import config as cfg
from services.debug_log import debug


class ASRService:
    def __init__(self):
        self.base_url = cfg.ASR_BASE_URL
        self.api_key = cfg.ASR_API_KEY
        self.model = cfg.ASR_MODEL_ID

    async def transcribe(self, audio_bytes: bytes, format: str = "wav") -> str:
        """音频 bytes -> 文本，兼容 OpenAI Whisper API (POST /v1/audio/transcriptions)。"""
        url = f"{self.base_url}/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.api_key}"}

        debug("ASR", "请求", url=url, model=self.model, audio_bytes=len(audio_bytes), format=format)

        # httpx multipart 需要文件对象，先落地为临时文件
        suffix = f".{format}"
        tmp_path = os.path.join(cfg.TEMP_DIR, f"asr_input{suffix}")
        with open(tmp_path, "wb") as f:
            f.write(audio_bytes)

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                with open(tmp_path, "rb") as audio_file:
                    files = {"file": (f"audio{suffix}", audio_file, f"audio/{format}")}
                    data = {"model": self.model, "language": "zh"}
                    resp = await client.post(url, headers=headers, files=files, data=data)
                    resp.raise_for_status()
                    result = resp.json()
                    text = result.get("text", "")
                    debug("ASR", "识别结果", text=text)
                    return text
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    async def transcribe_from_file(self, file_path: str) -> str:
        """从本地文件路径识别"""
        with open(file_path, "rb") as f:
            audio_bytes = f.read()
        ext = os.path.splitext(file_path)[1].lstrip(".")
        return await self.transcribe(audio_bytes, format=ext or "wav")


asr_service = ASRService()
