"""
Author: JimZhang
Date: 2026-06-01 21:05:34
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 23:18:47
FilePath: /SoulX-LiveAct/server/services/debug_log.py
Description: 调试日志工具。按模块打印详细输入输出，自动截断 base64/超长字段保持可读。
"""

import json
import logging
import config as cfg

_MAX_STR = 200  # 单个字符串字段最大打印长度，超出截断

logging.basicConfig(
    level=logging.DEBUG if cfg.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("liveact.server")


def _shorten(value):
    """递归压缩对象，截断超长字符串(如 base64/data URI)便于打印。"""
    if isinstance(value, str):
        if len(value) > _MAX_STR:
            return f"{value[:_MAX_STR]}…(共{len(value)}字符)"
        return value
    if isinstance(value, dict):
        return {k: _shorten(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_shorten(v) for v in value]
    return value


def debug(tag: str, msg: str = "", **fields):
    """打印一条调试日志。tag 标识来源模块，fields 为结构化字段(自动截断)。"""
    if not cfg.DEBUG:
        return
    parts = [f"[{tag}]"]
    if msg:
        parts.append(msg)
    if fields:
        safe = _shorten(fields)
        parts.append(json.dumps(safe, ensure_ascii=False, default=str))
    logger.debug(" ".join(parts))


def info(tag: str, msg: str):
    logger.info(f"[{tag}] {msg}")


def is_debug() -> bool:
    return cfg.DEBUG
