#!/usr/bin/env python3
"""
Author: JimZhang
Date: 2026-06-01 20:09:57
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 22:31:05
FilePath: /SoulX-LiveAct/server/run.py
Description: 服务端启动入口，配置见 server.ini。用法: python run.py
"""

import os
import sys

# 将 server 目录加入 path，便于直接导入 config / services
_DIR = os.path.dirname(os.path.abspath(__file__))
if _DIR not in sys.path:
    sys.path.insert(0, _DIR)

if __name__ == "__main__":
    import uvicorn
    import config as cfg

    print(f"""
╔══════════════════════════════════════════════════╗
║       数字人实时对话服务端 (独立部署)            ║
╠══════════════════════════════════════════════════╣
║  HTTP:      http://{cfg.SERVER_HOST}:{cfg.SERVER_PORT}
║  WebSocket: ws://{cfg.SERVER_HOST}:{cfg.SERVER_PORT}/ws/chat
║  前端:      http://{cfg.SERVER_HOST}:{cfg.SERVER_PORT}/
╠══════════════════════════════════════════════════╣
║  模型推理端: {cfg.LIVEACT_BASE_URL}
║  LLM:        {cfg.LLM_BASE_URL}
║  ASR:        {cfg.ASR_BASE_URL}
║  TTS:        {cfg.TTS_BASE_URL}
║  调试模式:   {'开启 (详细日志)' if cfg.DEBUG else '关闭'}
╚══════════════════════════════════════════════════╝
""")

    uvicorn.run(
        "app:app",
        host=cfg.SERVER_HOST,
        port=cfg.SERVER_PORT,
        reload=False,
        ws_ping_interval=30,
        ws_ping_timeout=30,
    )
