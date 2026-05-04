# -*- coding: utf-8 -*-
"""Windows 当前用户登录自启动：写入/删除 HKCU Run 注册表项，使用 pythonw 后台无控制台启动。"""

from __future__ import annotations

import os
import sys

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALUE_NAME = "EyeProtect"


def supported() -> bool:
    """仅 Windows 支持注册表自启动。"""
    return sys.platform == "win32"


def _main_script_path() -> str:
    """用于开机启动的入口脚本绝对路径。"""
    if getattr(sys, "frozen", False):
        return os.path.abspath(sys.executable)
    if sys.argv and sys.argv[0]:
        cand = os.path.abspath(sys.argv[0])
        if os.path.isfile(cand) and cand.lower().endswith((".py", ".pyw")):
            return cand
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")


def _pythonw_or_python() -> str:
    """优先使用同目录下的 pythonw.exe，避免登录后出现黑色控制台窗口。"""
    base = os.path.dirname(os.path.abspath(sys.executable))
    pythonw = os.path.join(base, "pythonw.exe")
    if os.path.isfile(pythonw):
        return pythonw
    return os.path.abspath(sys.executable)


def launch_command() -> str:
    """写入注册表的完整命令行（已加引号）。"""
    if getattr(sys, "frozen", False):
        return f'"{os.path.abspath(sys.executable)}"'
    py = _pythonw_or_python()
    script = _main_script_path()
    return f'"{py}" "{script}"'


def is_enabled() -> bool:
    """是否已在「当前用户」登录启动项中注册。"""
    if not supported():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, _VALUE_NAME)
        return True
    except OSError:
        return False


def set_enabled(enabled: bool) -> None:
    """启用或取消开机自启动。"""
    if not supported():
        return
    import winreg

    access = winreg.KEY_READ | winreg.KEY_SET_VALUE
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, access) as key:
        if enabled:
            cmd = launch_command()
            winreg.SetValueEx(key, _VALUE_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, _VALUE_NAME)
            except OSError:
                pass
