# 数字人实时对话服务端

独立部署的用户服务端，与 SoulX-LiveAct 模型推理端**完全解耦**：可部署在任意机器、任意 Python 环境，仅通过 HTTP API 访问各后端能力。

## 架构

```
React 前端  ──WebSocket/HTTP──▶  本服务 (FastAPI)  ──仅 HTTP API──▶  模型推理端 / LLM / ASR / TTS
```

模型推理端 (`demo.py`，需 GPU) 与本服务互不依赖代码，只通过 `server.ini` 中 `[liveact]` 指向的地址通信。

## 配置

全部配置在 `server.ini`，按需修改各后端地址和 key：

- `[server]` 本服务监听地址 / 端口 / 跨域
- `[liveact]` 模型推理端 API 地址 + api_key（与模型端 `con.ini` 一致）
- `[llm]` 大模型 (qwen3-14b)
- `[asr]` 语音识别 (SenseVoiceSmall)
- `[tts]` 语音合成 (CosyVoice2-0.5B)

也可用环境变量 `SERVER_CONFIG=/path/to/other.ini` 指定其他配置文件。

## 启动

```bash
cd server
chmod +x run.sh
./run.sh          # 读取 server.ini，自动安装缺失依赖并启动
```

手动启动：

```bash
pip install -r requirements.txt
python run.py
```

## 前端

```bash
cd web
yarn install
yarn build     # 产物输出到 web/dist，由 FastAPI 自动托管
yarn dev       # 开发模式热更新 http://localhost:3000
```

前端单独部署时，复制 `web/.env.example` 为 `web/.env` 填写后端地址。

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| WS | `/ws/chat` | 全双工实时对话 |
| GET | `/api/avatar` | 默认数字人形象(待机视频 + 全身图)地址 |
| POST | `/api/choreograph` | AI 动作编排 |
| POST | `/api/choreograph/dialogue` | 对话内容自动编排 |
| POST | `/api/choreograph/refine` | 编排迭代修改 |
| POST | `/api/choreograph/generate` | 一键编排+生成 |
| GET | `/api/health` | 健康检查 |

## 数字人形象

形象放在 `data/avater/{id}/` 下，每个形象包含:
- `figure_image.png` — 全身参考图，服务端启动即作为默认形象送入模型生成
- `mv/standby.mp4` — 待机循环视频，前端空闲时全屏循环播放

默认加载 `001`，可在 `server.ini` 的 `[avatar] default_id` 切换。形象资源经 `/avatar/{id}/...` 静态访问。
