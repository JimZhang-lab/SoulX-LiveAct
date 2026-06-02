"""
Author: JimZhang
Date: 2026-06-01 20:02:11
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 21:46:29
FilePath: /SoulX-LiveAct/server/config.py
Description: 服务端配置，从 server.ini 读取(可用环境变量 SERVER_CONFIG 指定路径)。
"""

import os
import configparser

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_INI_PATH = os.environ.get("SERVER_CONFIG", os.path.join(_BASE_DIR, "server.ini"))

_cp = configparser.ConfigParser()
if os.path.isfile(_INI_PATH):
    _cp.read(_INI_PATH, encoding="utf-8")
else:
    print(f"[Config] 配置文件不存在: {_INI_PATH}，使用内置默认值")


def _get(section, key, default=""):
    try:
        return _cp.get(section, key).strip()
    except Exception:
        return default


def _getint(section, key, default=0):
    try:
        return _cp.getint(section, key)
    except Exception:
        return default


def _getlist(section, key, default=None):
    raw = _get(section, key, "")
    if not raw:
        return default if default is not None else []
    return [x.strip() for x in raw.split(",") if x.strip()]


def _getbool(section, key, default=False):
    raw = _get(section, key, str(default))
    return raw.lower() in ("1", "true", "yes", "on")


# ==================== 本服务 ====================
SERVER_HOST = _get("server", "host", "0.0.0.0")
SERVER_PORT = _getint("server", "port", 8080)
CORS_ORIGINS = _getlist("server", "cors_origins", ["*"])
# 调试模式: 打印 ASR/LLM/TTS/动作编排/LiveAct 的详细输入输出
# 也可用环境变量 SERVER_DEBUG=1 覆盖开启
DEBUG = _getbool("server", "debug", False) or os.environ.get("SERVER_DEBUG", "").lower() in ("1", "true", "yes", "on")

# ==================== LiveAct 模型端 ====================
LIVEACT_BASE_URL = _get("liveact", "base_url", "http://127.0.0.1:5001")
LIVEACT_API_KEY = _get("liveact", "api_key", "")
# 模型输出分辨率 "宽*高"，需与模型端 con.ini 的 size 一致，用于形象图补边
LIVEACT_SIZE = _get("liveact", "size", "576*768")
# 是否把上传形象补边到模型比例(避免全身被裁切)
AVATAR_PAD = _get("liveact", "avatar_pad", "true").lower() in ("1", "true", "yes", "on")

# ==================== LLM ====================
LLM_BASE_URL = _get("llm", "base_url", "")
LLM_API_KEY = _get("llm", "api_key", "")
LLM_MODEL_ID = _get("llm", "model_id", "")
LLM_MAX_TOKENS = _getint("llm", "max_tokens", 10240)
LLM_SYSTEM_PROMPT = _get(
    "llm", "system_prompt",
    "你是一个友好的数字人助手，正在与用户进行实时视频对话。请用简洁自然的口语回复，每次回复控制在2-3句话以内。"
)

# ==================== ASR (SenseVoiceSmall) ====================
ASR_BASE_URL = _get("asr", "base_url", "")
ASR_API_KEY = _get("asr", "api_key", "")
ASR_MODEL_ID = _get("asr", "model_id", "SenseVoiceSmall")

# ==================== TTS (CosyVoice2-0.5B) ====================
TTS_BASE_URL = _get("tts", "base_url", "")
TTS_API_KEY = _get("tts", "api_key", "")
TTS_MODEL_ID = _get("tts", "model_id", "CosyVoice2-0.5B")
TTS_VOICE = _get("tts", "voice", "中文女")

# ==================== 数字人形象 (默认全身形象 + 待机视频) ====================
# 形象根目录(相对 server 目录或绝对路径)，每个形象一个子目录:
#   {AVATAR_DIR}/{id}/figure_image.png   全身参考图(送入模型生成)
#   {AVATAR_DIR}/{id}/mv/standby.mp4     待机循环视频(前端空闲时播放)
AVATAR_DIR = _get("avatar", "dir", "data/avater")
if not os.path.isabs(AVATAR_DIR):
    AVATAR_DIR = os.path.join(_BASE_DIR, AVATAR_DIR)
DEFAULT_AVATAR_ID = _get("avatar", "default_id", "001")

# ==================== 临时文件 ====================
TEMP_DIR = os.path.join(_BASE_DIR, "temp")
os.makedirs(TEMP_DIR, exist_ok=True)
