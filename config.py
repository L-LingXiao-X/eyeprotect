# -*- coding: utf-8 -*-
"""JSON 配置读写与默认值。"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

# 默认配置：
# - active_grace_sec：距上次键鼠事件超过该秒数后，不再累计「工作秒」（不动即暂停计时）；
# - idle_reset_sec：超过该秒数仍无事件则清空已累计的工作秒。
_DEFAULTS: Dict[str, Any] = {
    "work_duration_sec": 20 * 60,
    "rest_duration_sec": 20,
    "idle_reset_sec": 60,
    "active_grace_sec": 5.0,
    "config_path": "",
}


def default_config() -> Dict[str, Any]:
    """返回默认配置的副本（浅拷贝），避免调用方修改全局默认值。"""
    return dict(_DEFAULTS)


def resolve_config_path(explicit: str | None = None) -> str:
    """
    决定配置文件路径：优先 explicit，其次环境变量 EYEPROTECT_CONFIG，
    否则为 %APPDATA%\\eyeprotect\\config.json（Windows）。
    """
    if explicit and explicit.strip():
        return os.path.abspath(explicit.strip())
    env = os.environ.get("EYEPROTECT_CONFIG", "").strip()
    if env:
        return os.path.abspath(env)
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "eyeprotect")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "config.json")


def load_config(path: str | None = None) -> Dict[str, Any]:
    """
    读取 JSON 并与默认值合并；文件不存在或解析失败时返回完整默认配置。
    合并后写回 `config_path` 字段为实际使用的路径。
    """
    cfg = default_config()
    p = resolve_config_path(path)
    cfg["config_path"] = p
    if not os.path.isfile(p):
        return cfg
    try:
        with open(p, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            for k, v in raw.items():
                if k in cfg and v is not None:
                    cfg[k] = v
    except (OSError, json.JSONDecodeError):
        pass
    return cfg


def save_config(cfg: Dict[str, Any], path: str | None = None) -> None:
    """将配置字典写入 JSON；若未指定 path，使用 cfg['config_path'] 或 resolve。"""
    p = path or cfg.get("config_path") or resolve_config_path()
    out = dict(cfg)
    out["config_path"] = p
    folder = os.path.dirname(p)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
