"""
统一配置读取模块。

从项目根目录的 con.ini 读取所有启动/运行配置，
对外暴露一个 Config 单例，其他模块直接 import 使用：

    from config import cfg

    print(cfg.port)
    print(cfg.ckpt_dir)
    print(cfg.fp4_gemm)
"""

import os
import configparser
from dataclasses import dataclass, field

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_INI = os.path.join(_BASE_DIR, "con.ini")


def _bool(val: str) -> bool:
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Config:
    # [server]
    port: int = 5001
    api_port: int = 5002
    api_key: str = ""

    # [model]
    ckpt_dir: str = ""
    wav2vec_dir: str = ""
    size: str = "416*720"
    fps: int = 20
    seed: int = 42

    # [optimization]
    t5_cpu: bool = False
    fp8_kv_cache: bool = False
    fp8_gemm: bool = True
    fp4_gemm: bool = False
    block_offload: bool = False
    allow_local_path: bool = False

    # [run]
    cuda_devices: str = "0,1"
    nproc_per_node: int = 2
    channels_last_3d: bool = True

    # [output]
    video_save_path: str = "./generated_videos"

    def load(self, ini_path: str = _DEFAULT_INI):
        """从 ini 文件加载配置，缺失的字段保持默认值。"""
        if not os.path.isfile(ini_path):
            print(f"[Config] 配置文件不存在: {ini_path}，使用默认值")
            return self

        cp = configparser.ConfigParser()
        cp.read(ini_path, encoding="utf-8")

        # [server]
        if cp.has_section("server"):
            self.port = cp.getint("server", "port", fallback=self.port)
            self.api_port = cp.getint("server", "api_port", fallback=self.api_port)
            self.api_key = cp.get("server", "api_key", fallback=self.api_key).strip()

        # [model]
        if cp.has_section("model"):
            self.ckpt_dir = cp.get("model", "ckpt_dir", fallback=self.ckpt_dir).strip()
            self.wav2vec_dir = cp.get("model", "wav2vec_dir", fallback=self.wav2vec_dir).strip()
            self.size = cp.get("model", "size", fallback=self.size).strip()
            self.fps = cp.getint("model", "fps", fallback=self.fps)
            self.seed = cp.getint("model", "seed", fallback=self.seed)

        # [optimization]
        if cp.has_section("optimization"):
            self.t5_cpu = _bool(cp.get("optimization", "t5_cpu", fallback=str(self.t5_cpu)))
            self.fp8_kv_cache = _bool(cp.get("optimization", "fp8_kv_cache", fallback=str(self.fp8_kv_cache)))
            self.fp8_gemm = _bool(cp.get("optimization", "fp8_gemm", fallback=str(self.fp8_gemm)))
            self.fp4_gemm = _bool(cp.get("optimization", "fp4_gemm", fallback=str(self.fp4_gemm)))
            self.block_offload = _bool(cp.get("optimization", "block_offload", fallback=str(self.block_offload)))
            self.allow_local_path = _bool(cp.get("optimization", "allow_local_path", fallback=str(self.allow_local_path)))

        # [run]
        if cp.has_section("run"):
            self.cuda_devices = cp.get("run", "cuda_devices", fallback=self.cuda_devices).strip()
            self.nproc_per_node = cp.getint("run", "nproc_per_node", fallback=self.nproc_per_node)
            self.channels_last_3d = _bool(cp.get("run", "channels_last_3d", fallback=str(self.channels_last_3d)))

        # [output]
        if cp.has_section("output"):
            self.video_save_path = cp.get("output", "video_save_path", fallback=self.video_save_path).strip()

        return self

    def to_args_namespace(self):
        """
        转换为 argparse.Namespace 兼容对象，
        方便传给 DistributedVideoEngine(args) 等已有代码。
        """
        import argparse
        ns = argparse.Namespace()
        ns.ckpt_dir = self.ckpt_dir
        ns.wav2vec_dir = self.wav2vec_dir
        ns.size = self.size
        ns.fps = self.fps
        ns.seed = self.seed
        ns.t5_cpu = self.t5_cpu
        ns.fp8_kv_cache = self.fp8_kv_cache
        ns.fp8_gemm = self.fp8_gemm
        ns.fp4_gemm = self.fp4_gemm
        ns.block_offload = self.block_offload
        ns.video_save_path = self.video_save_path
        ns.port = self.port
        ns.api_port = self.api_port
        ns.api_key = self.api_key
        ns.allow_local_path = self.allow_local_path
        return ns


# 全局单例，import 即可用
cfg = Config().load()
