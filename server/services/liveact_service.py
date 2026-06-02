"""
Author: JimZhang
Date: 2026-06-01 20:33:05
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 23:08:54
FilePath: /SoulX-LiveAct/server/services/liveact_service.py
Description: LiveAct 视频生成服务的 HTTP 调用封装。
"""

import httpx
import os
import config as cfg
from services.debug_log import debug


class LiveActService:
    def __init__(self):
        self.base_url = cfg.LIVEACT_BASE_URL
        self.api_key = cfg.LIVEACT_API_KEY

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
        }

    async def generate(
        self,
        image_url: str,
        audio_url: str,
        prompt: str = "A person is speaking naturally.",
        fps: int = 20,
        stream_with_audio: bool = True,
        task_id: str = None,
    ) -> dict:
        """提交视频生成任务，image/audio 可为 URL 或 base64。"""
        payload = {
            "image": image_url,
            "audio": audio_url,
            "prompt": prompt,
            "fps": fps,
            "stream_with_audio": stream_with_audio,
        }
        if task_id:
            payload["task_id"] = task_id

        debug("LiveAct", "提交生成任务", url=f"{self.base_url}/api/generate", **payload)

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/generate",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            result = resp.json()
            debug("LiveAct", "生成任务响应", **result)
            return result

    async def get_status(self, task_id: str) -> dict:
        """查询任务状态"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.base_url}/api/status/{task_id}",
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()

    async def get_result(self, task_id: str) -> bytes:
        """下载生成的视频"""
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.get(
                f"{self.base_url}/api/result/{task_id}",
                headers=self._headers(),
            )
            if resp.status_code == 202:
                return None  # 任务未完成
            resp.raise_for_status()
            return resp.content

    async def get_stream_url(self, task_id: str) -> dict:
        """获取 HLS 流地址"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.base_url}/api/stream/{task_id}",
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()


liveact_service = LiveActService()
