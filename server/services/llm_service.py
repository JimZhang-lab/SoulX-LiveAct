"""
Author: JimZhang
Date: 2026-06-01 20:14:33
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 23:41:07
FilePath: /SoulX-LiveAct/server/services/llm_service.py
Description: LLM 服务，基于 OpenAI 兼容接口的流式/非流式对话。
"""

import asyncio
from typing import AsyncGenerator, List, Dict
from openai import AsyncOpenAI
import config as cfg
from services.debug_log import debug


class LLMService:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=cfg.LLM_BASE_URL,
            api_key=cfg.LLM_API_KEY,
        )
        self.model = cfg.LLM_MODEL_ID
        self.max_tokens = cfg.LLM_MAX_TOKENS
        self.system_prompt = cfg.LLM_SYSTEM_PROMPT

    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str = None,
    ) -> AsyncGenerator[str, None]:
        """流式生成回复，逐片段 yield 文本。"""
        sys_msg = {"role": "system", "content": system_prompt or self.system_prompt}
        full_messages = [sys_msg] + messages

        debug("LLM", "请求(stream)", model=self.model, system=sys_msg["content"], messages=messages)

        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            max_tokens=self.max_tokens,
            stream=True,
            temperature=0.7,
        )

        full_reply = ""
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                delta = chunk.choices[0].delta.content
                full_reply += delta
                yield delta

        debug("LLM", "完整回复(stream)", reply=full_reply)

    async def chat(self, messages: List[Dict[str, str]], system_prompt: str = None) -> str:
        """非流式，一次性返回完整回复。"""
        sys_msg = {"role": "system", "content": system_prompt or self.system_prompt}
        full_messages = [sys_msg] + messages

        debug("LLM", "请求", model=self.model, system=sys_msg["content"], messages=messages)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            max_tokens=self.max_tokens,
            stream=False,
            temperature=0.7,
        )
        reply = response.choices[0].message.content or ""
        debug("LLM", "回复", reply=reply)
        return reply


llm_service = LLMService()
