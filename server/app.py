"""
Author: JimZhang
Date: 2026-06-01 20:18:40
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 23:59:21
FilePath: /SoulX-LiveAct/server/app.py
Description: 数字人对话服务，FastAPI + WebSocket 全双工，串联 ASR/LLM/TTS/LiveAct。

WebSocket 消息协议 (JSON):
  收: audio | text | interrupt | set_avatar | config | choreograph | choreograph_manual
  发: asr_result | llm_delta | llm_done | tts_audio | video_ready | video_status | status | error
"""

import asyncio
import base64
import json
import os
import time
import uuid
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

import config as cfg
from services.asr_service import asr_service
from services.llm_service import llm_service
from services.tts_service import tts_service
from services.liveact_service import liveact_service
from services.action_service import action_service, ChoreographyResult
from services.image_utils import pad_avatar_to_aspect, parse_size, file_to_data_uri
from services.debug_log import debug, info

app = FastAPI(title="SoulX-LiveAct 数字人对话服务", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# React 前端静态产物
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "dist")
if os.path.isdir(WEB_DIR):
    app.mount("/assets", StaticFiles(directory=os.path.join(WEB_DIR, "assets")), name="assets")

# 数字人形象资源 (全身图 / 待机视频 / 帧序列)，供前端直接访问
if os.path.isdir(cfg.AVATAR_DIR):
    app.mount("/avatar", StaticFiles(directory=cfg.AVATAR_DIR), name="avatar")
else:
    info("Avatar", f"形象目录不存在: {cfg.AVATAR_DIR}")


def _avatar_paths(avatar_id: str):
    """返回某个形象的 (全身图路径, 待机视频路径)。"""
    base = os.path.join(cfg.AVATAR_DIR, avatar_id)
    return (
        os.path.join(base, "figure_image.png"),
        os.path.join(base, "mv", "standby.mp4"),
    )


def get_default_avatar_figure() -> Optional[str]:
    """把默认形象全身图读为 data URI，用于送入模型生成(找不到返回 None)。"""
    figure_path, _ = _avatar_paths(cfg.DEFAULT_AVATAR_ID)
    if not os.path.isfile(figure_path):
        info("Avatar", f"默认形象全身图不存在: {figure_path}")
        return None
    return prepare_avatar(file_to_data_uri(figure_path))


def prepare_avatar(image_field: str) -> str:
    """把形象图补边到模型输出比例，保证全身完整(未开启则原样返回)。"""
    if not cfg.AVATAR_PAD or not image_field:
        return image_field
    target_w, target_h = parse_size(cfg.LIVEACT_SIZE)
    out = pad_avatar_to_aspect(image_field, target_w, target_h)
    debug("Avatar", "形象补边", target=f"{target_w}*{target_h}",
          in_len=len(image_field), out_len=len(out), changed=(out != image_field))
    return out


# ==================== HTTP 接口 ====================

@app.get("/api/health")
async def health():
    return {"status": "ok", "time": time.time()}


@app.get("/api/avatar")
async def api_avatar():
    """返回默认数字人形象信息: 待机视频地址、全身图地址。供前端空闲时展示。"""
    avatar_id = cfg.DEFAULT_AVATAR_ID
    figure_path, standby_path = _avatar_paths(avatar_id)
    return {
        "avatar_id": avatar_id,
        "has_figure": os.path.isfile(figure_path),
        "figure_url": f"/avatar/{avatar_id}/figure_image.png",
        "standby_url": f"/avatar/{avatar_id}/mv/standby.mp4" if os.path.isfile(standby_path) else "",
    }


@app.get("/")
async def index():
    index_path = os.path.join(WEB_DIR, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return {"message": "前端未构建，请先 cd server/web && yarn build"}


# ==================== 动作编排 API ====================

from pydantic import BaseModel, Field
from typing import Optional, List


class ChoreographRequest(BaseModel):
    description: str = Field(..., description="动作描述，如'做一段开场白，先鞠躬再微笑然后开始说话'")
    duration_seconds: Optional[float] = Field(None, description="期望视频时长(秒)")
    fps: int = Field(20, description="目标帧率")
    context: Optional[str] = Field(None, description="额外上下文信息")


class DialogueChoreographRequest(BaseModel):
    dialogue_text: str = Field(..., description="对话文本内容")
    fps: int = Field(20, description="目标帧率")


class RefineChoreographRequest(BaseModel):
    current_actions: list = Field(..., description="当前编排的 actions 数组 [[start,end,action],...]")
    scene_description: str = Field("", description="当前场景描述")
    total_iterations: int = Field(10, description="当前总迭代数")
    fps: int = Field(20, description="帧率")
    feedback: str = Field(..., description="修改意见")


class GenerateWithChoreographyRequest(BaseModel):
    description: str = Field(..., description="动作描述")
    image: str = Field(..., description="数字人形象 (URL/base64)")
    audio: str = Field(..., description="音频 (URL/base64)")
    duration_seconds: Optional[float] = Field(None, description="期望时长")
    fps: int = Field(20, description="帧率")
    prompt: Optional[str] = Field(None, description="场景描述，不传则由 LLM 生成")


@app.post("/api/choreograph")
async def api_choreograph(req: ChoreographRequest):
    """根据自然语言描述生成动作时间轴，结果可直接用于 LiveAct 的 edit_prompt。"""
    try:
        result = await action_service.choreograph(
            user_description=req.description,
            duration_seconds=req.duration_seconds,
            fps=req.fps,
            context=req.context,
        )
        return {
            "status": "success",
            "data": {
                "scene_description": result.scene_description,
                "actions": [
                    {
                        "start_iter": a.start_iter,
                        "end_iter": a.end_iter,
                        "action": a.action,
                        "intensity": a.intensity,
                    }
                    for a in result.actions
                ],
                "total_iterations": result.total_iterations,
                "fps": result.fps,
                "notes": result.notes,
                "liveact_params": result.to_full_liveact_params(),
                # 兼容原始 dict 格式
                "liveact_edit_prompt_dict": result.to_liveact_edit_prompt_dict(),
            }
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/choreograph/dialogue")
async def api_choreograph_dialogue(req: DialogueChoreographRequest):
    """根据对话内容自动编排说话时的表情/动作，适用于实时对话场景。"""
    try:
        result = await action_service.choreograph_for_dialogue(
            dialogue_text=req.dialogue_text,
            fps=req.fps,
        )
        return {
            "status": "success",
            "data": {
                "scene_description": result.scene_description,
                "actions": [
                    {
                        "start_iter": a.start_iter,
                        "end_iter": a.end_iter,
                        "action": a.action,
                        "intensity": a.intensity,
                    }
                    for a in result.actions
                ],
                "total_iterations": result.total_iterations,
                "fps": result.fps,
                "notes": result.notes,
                "liveact_params": result.to_full_liveact_params(),
            }
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/choreograph/refine")
async def api_choreograph_refine(req: RefineChoreographRequest):
    """根据用户反馈调整已有的动作序列。"""
    try:
        from services.action_service import ActionItem
        current = ChoreographyResult(
            scene_description=req.scene_description,
            actions=[
                ActionItem(start_iter=a[0], end_iter=a[1], action=a[2], intensity="normal")
                for a in req.current_actions
            ],
            total_iterations=req.total_iterations,
            fps=req.fps,
            notes="",
        )
        result = await action_service.refine_choreography(current, req.feedback)
        return {
            "status": "success",
            "data": {
                "scene_description": result.scene_description,
                "actions": [
                    {
                        "start_iter": a.start_iter,
                        "end_iter": a.end_iter,
                        "action": a.action,
                        "intensity": a.intensity,
                    }
                    for a in result.actions
                ],
                "total_iterations": result.total_iterations,
                "fps": result.fps,
                "notes": result.notes,
                "liveact_params": result.to_full_liveact_params(),
            }
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/choreograph/generate")
async def api_choreograph_and_generate(req: GenerateWithChoreographyRequest):
    """一键流程: 描述 → LLM 编排 → LiveAct 生成 → 返回 task_id。"""
    try:
        # 1. LLM 编排动作
        result = await action_service.choreograph(
            user_description=req.description,
            duration_seconds=req.duration_seconds,
            fps=req.fps,
        )

        # 2. 调用 LiveAct 生成 (带编排出的 edit_prompt)
        liveact_payload = {
            "image": prepare_avatar(req.image),
            "audio": req.audio,
            "prompt": req.prompt or result.scene_description,
            "fps": result.fps,
            "stream_with_audio": True,
            "edit_prompt": result.to_liveact_edit_prompt(),
        }

        import httpx
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{cfg.LIVEACT_BASE_URL}/api/generate",
                headers={"Content-Type": "application/json", "X-API-Key": cfg.LIVEACT_API_KEY},
                json=liveact_payload,
            )
            resp.raise_for_status()
            gen_result = resp.json()

        return {
            "status": "success",
            "choreography": {
                "scene_description": result.scene_description,
                "actions": [
                    {"start_iter": a.start_iter, "end_iter": a.end_iter, "action": a.action, "intensity": a.intensity}
                    for a in result.actions
                ],
                "total_iterations": result.total_iterations,
                "notes": result.notes,
            },
            "generation": gen_result,
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ==================== WebSocket 全双工对话 ====================

class ConversationSession:
    """单个 WebSocket 对话会话的状态管理。"""

    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.session_id = uuid.uuid4().hex
        self.messages = []  # 对话历史 [{role, content}]
        # 默认加载内置全身形象，无需手动上传即可生成
        self.avatar_image: Optional[str] = get_default_avatar_figure()
        self.voice = cfg.TTS_VOICE
        self.system_prompt = cfg.LLM_SYSTEM_PROMPT
        self.interrupted = False
        self.state = "idle"  # idle | listening | thinking | speaking
        self.auto_choreograph = True  # 对话时是否自动 AI 编排动作

    async def send(self, msg: dict):
        debug("WS→前端", msg.get("type", "?"), session=self.session_id[:8], **{k: v for k, v in msg.items() if k != "type"})
        try:
            await self.ws.send_json(msg)
        except Exception:
            pass

    async def set_state(self, state: str):
        debug("状态", f"{self.state} → {state}", session=self.session_id[:8])
        self.state = state
        await self.send({"type": "status", "state": state})

    async def handle_audio(self, audio_b64: str):
        """处理用户语音: ASR -> LLM -> TTS -> LiveAct。"""
        await self.set_state("listening")

        # 1. ASR
        try:
            audio_bytes = base64.b64decode(audio_b64)
            text = await asr_service.transcribe(audio_bytes, format="wav")
        except Exception as e:
            await self.send({"type": "error", "message": f"ASR 失败: {e}"})
            await self.set_state("idle")
            return

        if not text.strip():
            await self.set_state("idle")
            return

        await self.send({"type": "asr_result", "text": text})

        # 2. LLM + TTS + 视频生成
        await self._process_text_input(text)

    async def handle_text(self, text: str):
        """处理用户文字输入。"""
        if not text.strip():
            return
        await self._process_text_input(text)

    async def _process_text_input(self, text: str):
        """核心流程: LLM 流式回复 -> 切句 TTS -> 触发视频生成。"""
        self.interrupted = False
        self.messages.append({"role": "user", "content": text})
        await self.set_state("thinking")

        # LLM 流式生成
        full_reply = ""
        sentence_buffer = ""
        sentences_for_tts = []

        try:
            async for delta in llm_service.chat_stream(self.messages, self.system_prompt):
                if self.interrupted:
                    break
                full_reply += delta
                sentence_buffer += delta
                await self.send({"type": "llm_delta", "text": delta})

                # 按句末标点切句，逐句送 TTS
                for sep in ["。", "！", "？", ".", "!", "?", "\n"]:
                    while sep in sentence_buffer:
                        sentence, sentence_buffer = sentence_buffer.split(sep, 1)
                        sentence = sentence.strip()
                        if sentence:
                            sentences_for_tts.append(sentence + sep)

        except Exception as e:
            await self.send({"type": "error", "message": f"LLM 失败: {e}"})
            await self.set_state("idle")
            return

        # 剩余 buffer
        if sentence_buffer.strip() and not self.interrupted:
            sentences_for_tts.append(sentence_buffer.strip())

        if not full_reply.strip():
            await self.set_state("idle")
            return

        self.messages.append({"role": "assistant", "content": full_reply})
        await self.send({"type": "llm_done", "text": full_reply})

        if self.interrupted:
            await self.set_state("idle")
            return

        # TTS 合成
        await self.set_state("speaking")
        tts_text = full_reply.strip()

        # 有形象时会生成带口型同步音频的视频，标记 has_video 让前端不要单独播 TTS(否则音画不同步)
        will_generate_video = bool(self.avatar_image) and not self.interrupted

        try:
            audio_bytes = await tts_service.synthesize(tts_text, voice=self.voice)
            audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
            await self.send({"type": "tts_audio", "data": audio_b64, "has_video": will_generate_video})
        except Exception as e:
            await self.send({"type": "error", "message": f"TTS 失败: {e}"})
            await self.set_state("idle")
            return

        # 触发 LiveAct 视频生成 (需已设置 avatar)
        if self.avatar_image and not self.interrupted:
            try:
                # 按配置决定是否 AI 编排动作
                choreography = None
                if self.auto_choreograph:
                    try:
                        choreography = await action_service.choreograph_for_dialogue(
                            dialogue_text=full_reply,
                            fps=20,
                        )
                        await self.send({
                            "type": "choreography",
                            "actions": [
                                {"start_iter": a.start_iter, "end_iter": a.end_iter, "action": a.action}
                                for a in choreography.actions
                            ],
                        })
                    except Exception as e:
                        # 编排失败不阻塞视频生成
                        debug("编排", "对话自动编排失败(降级为无编排)", error=str(e))

                tts_audio_b64_uri = f"data:audio/wav;base64,{audio_b64}"

                generate_kwargs = {
                    "image_url": self.avatar_image,
                    "audio_url": tts_audio_b64_uri,
                    "prompt": choreography.scene_description if choreography else "A person is speaking naturally.",
                    "fps": 20,
                    "stream_with_audio": True,
                }

                # 有编排结果时通过 httpx 直接带上 edit_prompt
                if choreography:
                    import httpx
                    payload = {
                        "image": self.avatar_image,
                        "audio": tts_audio_b64_uri,
                        "prompt": choreography.scene_description,
                        "fps": choreography.fps,
                        "stream_with_audio": True,
                        "edit_prompt": choreography.to_liveact_edit_prompt(),
                    }
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        resp = await client.post(
                            f"{cfg.LIVEACT_BASE_URL}/api/generate",
                            headers={"Content-Type": "application/json", "X-API-Key": cfg.LIVEACT_API_KEY},
                            json=payload,
                        )
                        resp.raise_for_status()
                        result = resp.json()
                else:
                    result = await liveact_service.generate(**generate_kwargs)

                task_id = result.get("task_id")
                if task_id:
                    await self.send({
                        "type": "video_ready",
                        "task_id": task_id,
                        "status_url": result.get("status_url", ""),
                        "stream_url": result.get("stream_url", ""),
                    })
                    # 后台轮询状态
                    asyncio.create_task(self._poll_video_status(task_id))
            except Exception as e:
                await self.send({"type": "error", "message": f"视频生成失败: {e}"})

        await self.set_state("idle")

    async def _poll_video_status(self, task_id: str):
        """后台轮询视频生成状态并推送给前端。"""
        for _ in range(300):  # 最多轮询 5 分钟
            await asyncio.sleep(1)
            try:
                status = await liveact_service.get_status(task_id)
                await self.send({"type": "video_status", "task_id": task_id, **status})
                if status.get("is_done"):
                    # 取 HLS 流地址
                    stream_info = await liveact_service.get_stream_url(task_id)
                    await self.send({
                        "type": "video_stream",
                        "task_id": task_id,
                        "m3u8_url": stream_info.get("m3u8_url", ""),
                    })
                    break
            except Exception:
                break

    async def handle_interrupt(self):
        """用户打断。"""
        self.interrupted = True
        await self.set_state("idle")

    async def handle_set_avatar(self, image: str):
        """设置数字人形象(补边到模型比例以保证全身完整)。"""
        self.avatar_image = prepare_avatar(image)
        await self.send({"type": "status", "state": "idle", "message": "数字人形象已设置"})

    async def handle_config(self, data: dict):
        """运行时配置更新。"""
        if "voice" in data:
            self.voice = data["voice"]
        if "prompt" in data:
            self.system_prompt = data["prompt"]
        if "avatar" in data:
            self.avatar_image = prepare_avatar(data["avatar"])
        if "auto_choreograph" in data:
            self.auto_choreograph = bool(data["auto_choreograph"])
        await self.send({"type": "status", "state": self.state, "message": "配置已更新"})

    async def handle_choreograph(self, msg: dict):
        """手动触发 AI 动作编排，可选直接生成视频。

        msg: {"type": "choreograph", "description": "...", "duration": 10, "audio": "..."}
        """
        description = msg.get("description", "")
        duration = msg.get("duration")
        audio_data = msg.get("audio")

        if not description:
            await self.send({"type": "error", "message": "缺少 description 参数"})
            return

        try:
            await self.set_state("thinking")
            result = await action_service.choreograph(
                user_description=description,
                duration_seconds=duration,
                fps=20,
            )

            await self.send({
                "type": "choreography_result",
                "scene_description": result.scene_description,
                "actions": [
                    {"start_iter": a.start_iter, "end_iter": a.end_iter, "action": a.action, "intensity": a.intensity}
                    for a in result.actions
                ],
                "total_iterations": result.total_iterations,
                "fps": result.fps,
                "notes": result.notes,
                "liveact_params": result.to_full_liveact_params(),
            })

            # 同时给了音频和 avatar 时直接生成视频
            if audio_data and self.avatar_image:
                import httpx
                payload = {
                    "image": self.avatar_image,
                    "audio": audio_data if audio_data.startswith(("http", "data:")) else f"data:audio/wav;base64,{audio_data}",
                    "prompt": result.scene_description,
                    "fps": result.fps,
                    "stream_with_audio": True,
                    "edit_prompt": result.to_liveact_edit_prompt(),
                }
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(
                        f"{cfg.LIVEACT_BASE_URL}/api/generate",
                        headers={"Content-Type": "application/json", "X-API-Key": cfg.LIVEACT_API_KEY},
                        json=payload,
                    )
                    resp.raise_for_status()
                    gen_result = resp.json()

                task_id = gen_result.get("task_id")
                if task_id:
                    await self.send({
                        "type": "video_ready",
                        "task_id": task_id,
                        "status_url": gen_result.get("status_url", ""),
                        "stream_url": gen_result.get("stream_url", ""),
                    })
                    asyncio.create_task(self._poll_video_status(task_id))

        except Exception as e:
            await self.send({"type": "error", "message": f"动作编排失败: {e}"})
        finally:
            await self.set_state("idle")

    async def handle_choreograph_manual(self, msg: dict):
        """应用手动设置的编排，直接调用 LiveAct 生成视频。

        msg: {"type": "choreograph_manual", "scene_description": "...",
              "edit_prompt": [[0,3,"微笑"],[4,7,"点头"]], "fps": 20, "audio": "..."(可选)}
        """
        scene_description = msg.get("scene_description", "一个人在说话")
        edit_prompt = msg.get("edit_prompt", [])
        fps = msg.get("fps", 20)
        audio_data = msg.get("audio")

        if not self.avatar_image:
            await self.send({"type": "error", "message": "请先设置数字人形象"})
            return

        if not audio_data:
            await self.send({"type": "error", "message": "手动编排模式需要提供音频 (通过设置面板或先进行对话)"})
            return

        try:
            await self.set_state("speaking")

            import httpx
            payload = {
                "image": self.avatar_image,
                "audio": audio_data if audio_data.startswith(("http", "data:")) else f"data:audio/wav;base64,{audio_data}",
                "prompt": scene_description,
                "fps": fps,
                "stream_with_audio": True,
                "edit_prompt": edit_prompt,
            }
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{cfg.LIVEACT_BASE_URL}/api/generate",
                    headers={"Content-Type": "application/json", "X-API-Key": cfg.LIVEACT_API_KEY},
                    json=payload,
                )
                resp.raise_for_status()
                gen_result = resp.json()

            task_id = gen_result.get("task_id")
            if task_id:
                await self.send({
                    "type": "video_ready",
                    "task_id": task_id,
                    "status_url": gen_result.get("status_url", ""),
                    "stream_url": gen_result.get("stream_url", ""),
                })
                asyncio.create_task(self._poll_video_status(task_id))

        except Exception as e:
            await self.send({"type": "error", "message": f"视频生成失败: {e}"})
        finally:
            await self.set_state("idle")


@app.websocket("/ws/chat")
async def websocket_chat(ws: WebSocket):
    await ws.accept()
    session = ConversationSession(ws)
    info("WS", f"客户端已连接 session={session.session_id[:8]}")
    await session.send({"type": "status", "state": "idle", "session_id": session.session_id})

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await session.send({"type": "error", "message": "无效的 JSON 消息"})
                continue

            msg_type = msg.get("type", "")
            debug("前端→WS", msg_type, session=session.session_id[:8],
                  **{k: v for k, v in msg.items() if k != "type"})

            if msg_type == "audio":
                asyncio.create_task(session.handle_audio(msg.get("data", "")))
            elif msg_type == "text":
                asyncio.create_task(session.handle_text(msg.get("data", "")))
            elif msg_type == "interrupt":
                await session.handle_interrupt()
            elif msg_type == "set_avatar":
                await session.handle_set_avatar(msg.get("image", ""))
            elif msg_type == "config":
                await session.handle_config(msg)
            elif msg_type == "choreograph":
                # AI 编排模式
                asyncio.create_task(session.handle_choreograph(msg))
            elif msg_type == "choreograph_manual":
                # 手动编排，直接应用
                asyncio.create_task(session.handle_choreograph_manual(msg))
            else:
                await session.send({"type": "error", "message": f"未知消息类型: {msg_type}"})

    except WebSocketDisconnect:
        info("WS", f"客户端断开 session={session.session_id[:8]}")
    except Exception as e:
        try:
            await session.send({"type": "error", "message": str(e)})
        except Exception:
            pass


# ==================== 启动入口 ====================

if __name__ == "__main__":
    import uvicorn
    print(f"\n🚀 数字人对话服务启动: http://{cfg.SERVER_HOST}:{cfg.SERVER_PORT}")
    print(f"   WebSocket: ws://{cfg.SERVER_HOST}:{cfg.SERVER_PORT}/ws/chat")
    print(f"   前端: http://{cfg.SERVER_HOST}:{cfg.SERVER_PORT}/\n")
    uvicorn.run(app, host=cfg.SERVER_HOST, port=cfg.SERVER_PORT)
