#!/bin/bash
#
# SoulX-LiveAct 模型服务启动脚本
# 所有配置从 con.ini 读取，无需手动传参
#
# 用法:
#   chmod +x run.sh
#   ./run.sh
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ==================== 从 con.ini 读取配置 ====================
INI_FILE="$SCRIPT_DIR/con.ini"

if [ ! -f "$INI_FILE" ]; then
    echo "❌ 配置文件不存在: $INI_FILE"
    echo "   请先复制 con.ini.example 为 con.ini 并修改配置"
    exit 1
fi

# 简易 ini 解析函数
get_ini_value() {
    local section=$1
    local key=$2
    local default=$3
    local value
    value=$(python3 -c "
import configparser
cp = configparser.ConfigParser()
cp.read('$INI_FILE', encoding='utf-8')
try:
    print(cp.get('$section', '$key'))
except:
    print('$default')
" 2>/dev/null)
    echo "$value"
}

# 读取 [run] 配置
CUDA_DEVICES=$(get_ini_value "run" "cuda_devices" "0,1")
NPROC=$(get_ini_value "run" "nproc_per_node" "2")
CHANNELS_LAST=$(get_ini_value "run" "channels_last_3d" "true")

# 读取 [server] 配置
PORT=$(get_ini_value "server" "port" "5001")
API_PORT=$(get_ini_value "server" "api_port" "5002")

# 读取 [model] 配置
SIZE=$(get_ini_value "model" "size" "576*768")
CKPT_DIR=$(get_ini_value "model" "ckpt_dir" "")
WAV2VEC_DIR=$(get_ini_value "model" "wav2vec_dir" "")

# ==================== 参数校验 ====================
if [ -z "$CKPT_DIR" ] || [ "$CKPT_DIR" = "/path/to/LiveAct" ]; then
    echo "❌ 请在 con.ini [model] 中设置 ckpt_dir"
    exit 1
fi

if [ -z "$WAV2VEC_DIR" ] || [ "$WAV2VEC_DIR" = "/path/to/chinese-wav2vec2-base" ]; then
    echo "❌ 请在 con.ini [model] 中设置 wav2vec_dir"
    exit 1
fi

if [ ! -d "$CKPT_DIR" ]; then
    echo "❌ 模型目录不存在: $CKPT_DIR"
    exit 1
fi

if [ ! -d "$WAV2VEC_DIR" ]; then
    echo "❌ wav2vec 目录不存在: $WAV2VEC_DIR"
    exit 1
fi

# ==================== 设置环境变量 ====================
export CUDA_VISIBLE_DEVICES="$CUDA_DEVICES"

if [ "$CHANNELS_LAST" = "true" ] || [ "$CHANNELS_LAST" = "True" ] || [ "$CHANNELS_LAST" = "1" ]; then
    export USE_CHANNELS_LAST_3D=1
fi

# 随机 master_port 避免冲突
MASTER_PORT=$(shuf -n 1 -i 10000-65535)

# ==================== 打印启动信息 ====================
echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║          SoulX-LiveAct 模型推理服务                      ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  配置文件:   $INI_FILE"
echo "║  GPU:        CUDA_VISIBLE_DEVICES=$CUDA_DEVICES"
echo "║  进程数:     $NPROC"
echo "║  分辨率:     $SIZE"
echo "║  GUI端口:    $PORT  (演示页面)"
echo "║  API端口:    $API_PORT  (纯API, 需X-API-Key)"
echo "║  模型目录:   $CKPT_DIR"
echo "║  Master端口: $MASTER_PORT"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# ==================== 启动服务 ====================
# 优先使用 torchrun 命令；若不存在则回退到 python -m torch.distributed.run
if command -v torchrun >/dev/null 2>&1; then
    exec torchrun \
        --nproc_per_node="$NPROC" \
        --master_port="$MASTER_PORT" \
        demo.py
else
    echo "⚠️  未找到 torchrun 命令，改用 python -m torch.distributed.run"
    exec python -m torch.distributed.run \
        --nproc_per_node="$NPROC" \
        --master_port="$MASTER_PORT" \
        demo.py
fi
