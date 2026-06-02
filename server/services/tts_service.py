"""
Author: JimZhang
Date: 2026-06-01 20:47:52
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 22:19:38
FilePath: /SoulX-LiveAct/server/services/tts_service.py
Description: TTS 服务，调用 OpenAI 兼容接口 (CosyVoice2-0.5B) 将文本转音频。
"""

import httpx
import os
from typing import AsyncGenerator
import config as cfg
from services.debug_log import debug


class TTSService:
    def __init__(self):
        self.base_url = cfg.TTS_BASE_URL
        self.api_key = cfg.TTS_API_KEY
        self.model = cfg.TTS_MODEL_ID
        self.voice = cfg.TTS_VOICE

    async def synthesize(self, text: str, voice: str = None) -> bytes:
        """文本 -> 音频 bytes，兼容 OpenAI TTS API (POST /v1/audio/speech)。"""
        url = f"{self.base_url}/v1/audio/speech"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "input": text,
            "voice": voice or self.voice,
            "response_format": "wav",
        }

        debug("TTS", "请求", url=url, model=self.model, voice=payload["voice"], text=text)

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            debug("TTS", "合成完成", audio_bytes=len(resp.content))
            return resp.content

    async def synthesize_stream(self, text: str, voice: str = None) -> AsyncGenerator[bytes, None]:
        """流式合成，逐块 yield 音频数据。"""
        url = f"{self.base_url}/v1/audio/speech"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "input": text,
            "voice": voice or self.voice,
            "response_format": "wav",
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as resp:
                resp.raise_for_status()
                async for chunk in resp.aiter_bytes(chunk_size=4096):
                    yield chunk

    async def synthesize_to_file(self, text: str, output_path: str, voice: str = None) -> str:
        """合成并保存到文件"""
        audio_bytes = await self.synthesize(text, voice)
        with open(output_path, "wb") as f:
            f.write(audio_bytes)
        return output_path


tts_service = TTSService()
