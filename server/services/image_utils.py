"""
Author: JimZhang
Date: 2026-06-01 20:51:09
LastEditors: 很拉风的James
LastEditTime: 2026-06-01 23:30:22
FilePath: /SoulX-LiveAct/server/services/image_utils.py
Description: 数字人形象预处理。把形象图补边到模型输出比例，避免远程 cover 裁剪裁掉全身。
"""

import base64
import io

try:
    from PIL import Image
    _PIL_OK = True
except ImportError:
    _PIL_OK = False


def parse_size(size_str, default=(576, 768)):
    """解析 "宽*高" 字符串为 (w, h)，失败时返回默认值。"""
    try:
        w, h = str(size_str).lower().split("*")
        return int(w), int(h)
    except Exception:
        return default


def pad_image_to_aspect(img, target_w, target_h, pad_color=(0, 0, 0)):
    """按目标宽高比给 PIL 图像补边(letterbox)，不裁剪、不缩放原内容，保证全身完整。"""
    w, h = img.size
    target_ratio = target_w / target_h
    cur_ratio = w / h

    # 比例已一致，无需补边
    if abs(cur_ratio - target_ratio) < 1e-3:
        return img

    if cur_ratio > target_ratio:
        # 图像偏宽 -> 上下补边
        new_w, new_h = w, round(w / target_ratio)
    else:
        # 图像偏高/偏窄 -> 左右补边
        new_w, new_h = round(h * target_ratio), h

    canvas = Image.new("RGB", (new_w, new_h), pad_color)
    canvas.paste(img, ((new_w - w) // 2, (new_h - h) // 2))
    return canvas


def pad_avatar_to_aspect(image_field, target_w, target_h, pad_color=(0, 0, 0)):
    """把 base64 / data URI 形象图补边到目标比例，返回 PNG data URI。

    - http(s) URL: 原样返回(远程图无法在此安全获取，交由模型端处理)
    - 缺少 Pillow 或解析失败: 原样返回，不阻塞主流程
    """
    if not _PIL_OK or not isinstance(image_field, str) or not image_field.strip():
        return image_field

    raw = image_field.strip()
    if raw.startswith(("http://", "https://")):
        return image_field

    b64 = raw.split(",", 1)[1] if raw.startswith("data:") and "," in raw else raw
    try:
        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
    except Exception:
        return image_field

    padded = pad_image_to_aspect(img, target_w, target_h, pad_color)
    buf = io.BytesIO()
    padded.save(buf, format="PNG")
    out_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{out_b64}"


def file_to_data_uri(path):
    """把本地图片文件读为 PNG/JPEG data URI，失败返回 None。"""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except Exception:
        return None
    ext = path.lower().rsplit(".", 1)[-1]
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else "image/png"
    return f"data:{mime};base64,{base64.b64encode(raw).decode('utf-8')}"
