# -*- coding: utf-8 -*-
"""全屏强制休息窗口：置顶、抢占输入，倒计时结束后回调。"""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional


class RestWindow:
    """
    在指定 master（通常为隐藏根 Tk）上创建全屏 Toplevel：
    显示大号倒计时文字；置顶、尝试全局 grab，减少用户绕过（无法防御任务管理器等系统级手段）。
    """

    def __init__(
        self,
        master: tk.Misc,
        duration_sec: int,
        on_complete: Callable[[], None],
    ) -> None:
        self._master = master
        self._duration_sec = max(1, int(duration_sec))
        self._on_complete = on_complete
        self._top: Optional[tk.Toplevel] = None
        self._label: Optional[tk.Label] = None
        self._remaining: int = self._duration_sec
        self._after_id: Optional[str] = None

    def show(self) -> None:
        """创建窗口、进入全屏与置顶并开始倒计时（须在 Tk 主线程调用）。"""
        self._top = tk.Toplevel(self._master)
        self._top.title("休息")
        self._top.attributes("-topmost", True)
        try:
            self._top.attributes("-fullscreen", True)
        except tk.TclError:
            self._top.geometry(f"{self._top.winfo_screenwidth()}x{self._top.winfo_screenheight()}+0+0")
        self._top.overrideredirect(True)
        self._top.configure(bg="#1a1a2e")
        self._top.lift()
        self._top.focus_force()

        self._label = tk.Label(
            self._top,
            text="",
            font=("Segoe UI", 72, "bold"),
            fg="#eaeaea",
            bg="#1a1a2e",
        )
        self._label.pack(expand=True)
        self._top.update_idletasks()

        try:
            self._top.grab_set_global()
        except tk.TclError:
            try:
                self._top.grab_set()
            except tk.TclError:
                pass

        self._top.protocol("WM_DELETE_WINDOW", self._ignore_close)
        self._bind_blockers()
        self._tick()

    def _ignore_close(self) -> None:
        """禁止通过窗口管理器关闭（休息未完成前）。"""
        pass

    def _bind_blockers(self) -> None:
        """尽量拦截常见快捷键（无法保证全部系统组合键）。"""
        if self._top is None:
            return
        seq = ("<Alt-F4>", "<Escape>", "<Control-q>", "<Control-w>", "<Meta-q>")
        for s in seq:
            self._top.bind_all(s, self._swallow)

    def _swallow(self, _event: object) -> str:
        return "break"

    def _tick(self) -> None:
        """每秒刷新显示；显示 0 后立即结束，总时长等于 duration_sec 秒。"""
        if self._top is None or self._label is None:
            return
        self._label.config(text=f"请休息 {self._remaining} 秒")
        if self._remaining <= 0:
            self._finish()
            return
        self._remaining -= 1
        self._after_id = self._top.after(1000, self._tick)

    def _finish(self) -> None:
        """释放 grab、销毁窗口并调用 on_complete。"""
        if self._top is None:
            return
        if self._after_id is not None:
            try:
                self._top.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        try:
            self._top.grab_release()
        except tk.TclError:
            pass
        for s in ("<Alt-F4>", "<Escape>", "<Control-q>", "<Control-w>", "<Meta-q>"):
            try:
                self._top.unbind_all(s)
            except tk.TclError:
                pass
        try:
            self._top.destroy()
        except tk.TclError:
            pass
        self._top = None
        self._label = None
        self._on_complete()
