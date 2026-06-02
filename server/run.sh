#!/bin/bash
###
# Author: JimZhang
# Date: 2026-06-01 20:11:34
# LastEditors: 很拉风的James
# LastEditTime: 2026-06-01 22:05:48
# FilePath: /SoulX-LiveAct/server/run.sh
# Description: 服务端启动脚本，读取 server.ini 并以当前 Python 环境运行。
###

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PY=python
command -v python >/dev/null 2>&1 || PY=python3
echo "✅ 使用 python: $(which $PY)"

# ==================== 配置文件检查 ====================
INI_FILE="$SCRIPT_DIR/server.ini"
if [ ! -f "$INI_FILE" ]; then
    echo "❌ 配置文件不存在: $INI_FILE"
    exit 1
fi

# ==================== 读取端口/地址 ====================
PORT=$($PY -c "
import configparser
cp = configparser.ConfigParser()
cp.read('$INI_FILE', encoding='utf-8')
print(cp.getint('server', 'port', fallback=8080))
" 2>/dev/null)

HOST=$($PY -c "
import configparser
cp = configparser.ConfigParser()
cp.read('$INI_FILE', encoding='utf-8')
print(cp.get('server', 'host', fallback='0.0.0.0'))
" 2>/dev/null)

# ==================== 检查依赖 ====================
if ! $PY -c "import fastapi" >/dev/null 2>&1; then
    echo "📦 检测到缺少依赖，正在安装 server/requirements.txt ..."
    $PY -m pip install -r "$SCRIPT_DIR/requirements.txt"
fi

# ==================== 启动信息 ====================
echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║        数字人对话服务端 (独立部署)               ║"
echo "╠══════════════════════════════════════════════════╣"
echo "║  Python:    $(which $PY)"
echo "║  HTTP:      http://$HOST:$PORT"
echo "║  WebSocket: ws://$HOST:$PORT/ws/chat"
echo "║  前端:      http://$HOST:$PORT/"
echo "║  配置:      $INI_FILE"
echo "╚══════════════════════════════════════════════════╝"
echo ""

# ==================== 启动服务 ====================
exec $PY run.py
