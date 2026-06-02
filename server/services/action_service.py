"""
Author: JimZhang
Date: 2026-06-01 20:05:18
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 23:52:40
FilePath: /SoulX-LiveAct/server/services/action_service.py
Description: 动作编排服务，用 LLM 结构化输出生成 LiveAct 可用的 edit_prompt 时间轴。
"""

import json
from typing import List, Optional
from dataclasses import dataclass
from openai import AsyncOpenAI
import config as cfg
from services.debug_log import debug


# ==================== 结构化输出 Schema ====================

ACTION_SEQUENCE_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "action_choreography",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "scene_description": {
                    "type": "string",
                    "description": "整体场景描述，用于 LiveAct 的 prompt 字段"
                },
                "actions": {
                    "type": "array",
                    "description": "按时间顺序排列的动作序列",
                    "items": {
                        "type": "object",
                        "properties": {
                            "start_iter": {
                                "type": "integer",
                                "description": "动作开始的迭代帧索引 (从0开始，每个iter约1.6秒@20fps)"
                            },
                            "end_iter": {
                                "type": "integer",
                                "description": "动作结束的迭代帧索引"
                            },
                            "action": {
                                "type": "string",
                                "description": "动作/表情描述，如'微笑'、'向前鞠躬'、'睁大眼睛'、'手在面前挥动'"
                            },
                            "intensity": {
                                "type": "string",
                                "enum": ["subtle", "normal", "exaggerated"],
                                "description": "动作强度"
                            }
                        },
                        "required": ["start_iter", "end_iter", "action", "intensity"],
                        "additionalProperties": False
                    }
                },
                "total_iterations": {
                    "type": "integer",
                    "description": "总迭代数，决定视频总时长"
                },
                "fps": {
                    "type": "integer",
                    "description": "建议帧率，通常为20或24"
                },
                "notes": {
                    "type": "string",
                    "description": "编排说明或注意事项"
                }
            },
            "required": ["scene_description", "actions", "total_iterations", "fps", "notes"],
            "additionalProperties": False
        }
    }
}

# 系统提示词
CHOREOGRAPHY_SYSTEM_PROMPT = """你是一个专业的数字人动作编排师。你的任务是根据用户的描述，生成精确的动作时间轴序列。

## 时间规则
- 每个 iteration 对应约 1.28 秒的视频 (8帧 × 4倍VAE步长 / 25fps基准)
- 在 20fps 下，每个 iteration ≈ 1.6 秒
- 在 24fps 下，每个 iteration ≈ 1.33 秒
- 动作之间可以有重叠，但建议保持连贯

## 可用动作类型
### 表情类
- 微笑、大笑、苦笑、惊讶、疑惑、生气、悲伤、害羞、眨眼、睁大眼睛、皱眉

### 头部动作
- 点头、摇头、歪头、抬头、低头、转头

### 身体动作
- 鞠躬、挥手、招手、拍手、耸肩、双手合十、手在面前挥动、竖大拇指

### 说话相关
- 自然说话、激动说话、低声说话、大声说话

### 复合动作 (可组合描述)
- "陶醉的跟着音乐点头"
- "一边说话一边微笑"
- "惊讶地睁大眼睛然后大笑"

## 编排原则
1. 动作要自然过渡，避免突兀切换
2. 重复描述可以加强效果（如"微笑！微笑！"）
3. 开头和结尾建议有明确的起止动作
4. 对话场景中，说话间隙可以插入表情变化
5. intensity 为 exaggerated 时，建议在 action 中重复描述以加强效果

## 输出要求
- start_iter 和 end_iter 必须是非负整数
- end_iter > start_iter
- actions 数组按 start_iter 升序排列
- total_iterations 应覆盖所有动作的最大 end_iter
"""


@dataclass
class ActionItem:
    start_iter: int
    end_iter: int
    action: str
    intensity: str = "normal"


@dataclass
class ChoreographyResult:
    scene_description: str
    actions: List[ActionItem]
    total_iterations: int
    fps: int
    notes: str

    def to_liveact_edit_prompt(self) -> list:
        """转为 LiveAct edit_prompt 列表格式: [[start, end, "action"], ...]"""
        result = []
        for a in self.actions:
            # exaggerated 强度时重复描述以加强效果
            action_text = a.action
            if a.intensity == "exaggerated":
                action_text = f"{a.action}！{a.action}！"
            result.append([a.start_iter, a.end_iter, action_text])
        return result

    def to_liveact_edit_prompt_dict(self) -> dict:
        """转为 LiveAct 原始 dict 格式: {"[0, 4]": "动作描述", ...}"""
        result = {}
        for a in self.actions:
            action_text = a.action
            if a.intensity == "exaggerated":
                action_text = f"{a.action}！{a.action}！"
            key = f"[{a.start_iter}, {a.end_iter}]"
            result[key] = action_text
        return result

    def to_full_liveact_params(self) -> dict:
        """生成完整的 LiveAct 调用参数。"""
        return {
            "prompt": self.scene_description,
            "edit_prompt": self.to_liveact_edit_prompt(),
            "fps": self.fps,
        }


class ActionChoreographyService:
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=cfg.LLM_BASE_URL,
            api_key=cfg.LLM_API_KEY,
        )
        self.model = cfg.LLM_MODEL_ID

    async def choreograph(
        self,
        user_description: str,
        duration_seconds: float = None,
        fps: int = 20,
        context: str = None,
    ) -> ChoreographyResult:
        """
        根据用户描述生成动作编排序列。

        Args:
            user_description: 动作的自然语言描述
            duration_seconds: 期望时长(秒)，不传则由 LLM 决定
            fps: 目标帧率
            context: 额外上下文(对话内容、场景信息等)
        """
        user_msg = f"请为以下场景编排动作序列:\n\n{user_description}"

        if duration_seconds:
            iter_per_sec = fps / (8 * 4 / 25)  # 约 0.78 iter/sec @20fps
            estimated_iters = int(duration_seconds * iter_per_sec)
            user_msg += f"\n\n期望时长: 约 {duration_seconds} 秒 (约 {estimated_iters} 个 iteration)"

        if context:
            user_msg += f"\n\n上下文信息: {context}"

        user_msg += f"\n\n目标帧率: {fps} fps"

        messages = [
            {"role": "system", "content": CHOREOGRAPHY_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]

        debug("编排", "请求", model=self.model, user_msg=user_msg, fps=fps, duration=duration_seconds)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format=ACTION_SEQUENCE_SCHEMA,
            temperature=0.7,
            max_tokens=cfg.LLM_MAX_TOKENS,
        )

        raw_content = response.choices[0].message.content
        debug("编排", "LLM 原始返回", raw=raw_content)
        data = json.loads(raw_content)

        actions = [
            ActionItem(
                start_iter=a["start_iter"],
                end_iter=a["end_iter"],
                action=a["action"],
                intensity=a.get("intensity", "normal"),
            )
            for a in data["actions"]
        ]

        result = ChoreographyResult(
            scene_description=data["scene_description"],
            actions=actions,
            total_iterations=data["total_iterations"],
            fps=data.get("fps", fps),
            notes=data.get("notes", ""),
        )
        debug(
            "编排", "结果",
            scene_description=result.scene_description,
            total_iterations=result.total_iterations,
            fps=result.fps,
            edit_prompt=result.to_liveact_edit_prompt(),
            notes=result.notes,
        )
        return result

    async def choreograph_for_dialogue(
        self,
        dialogue_text: str,
        speaker_role: str = "assistant",
        fps: int = 20,
    ) -> ChoreographyResult:
        """根据对话内容自动编排说话时的表情/动作，用于实时对话场景。"""
        # 估算说话时长: 中文约 4 字/秒
        char_count = len(dialogue_text)
        estimated_duration = max(3, char_count / 4)

        description = (
            f"数字人正在说以下内容，请根据语义和情感编排合适的表情和动作:\n"
            f"「{dialogue_text}」\n\n"
            f"要求:\n"
            f"- 说话时保持自然的表情变化\n"
            f"- 根据内容情感添加合适的表情(开心的内容配微笑，疑问配歪头等)\n"
            f"- 适当添加手势和头部动作增加自然感\n"
            f"- 总时长约 {estimated_duration:.0f} 秒"
        )

        return await self.choreograph(
            user_description=description,
            duration_seconds=estimated_duration,
            fps=fps,
        )

    async def refine_choreography(
        self,
        current_result: ChoreographyResult,
        feedback: str,
    ) -> ChoreographyResult:
        """根据用户反馈修改已有编排。"""
        current_json = json.dumps(current_result.to_full_liveact_params(), ensure_ascii=False, indent=2)

        description = (
            f"当前编排方案:\n```json\n{current_json}\n```\n\n"
            f"用户反馈: {feedback}\n\n"
            f"请根据反馈修改编排方案。"
        )

        return await self.choreograph(
            user_description=description,
            fps=current_result.fps,
        )


action_service = ActionChoreographyService()
