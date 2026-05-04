# -*- coding: utf-8 -*-
"""
程序入口：主线程阻塞于 pystray.Icon.run；
Tk 在专用线程内创建 Tk() 并 mainloop；队列在线程间传递休息与退出事件。
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from typing import Optional

import pystray
from PIL import Image, ImageDraw

import autostart
import config as cfgmod
from input_listener import InputListener
from rest_window import RestWindow
from timer_controller import TimerController


def _create_tray_image() -> Image.Image:
    """生成简单托盘图标（RGBA，Windows 通知区兼容性更好）。"""
    img = Image.new("RGBA", (64, 64), color=(46, 160, 67, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((16, 16, 48, 48), fill=(255, 255, 255, 255))
    return img


class EyeProtectApp:
    """
    组装各模块。
    pystray 要求在本进程主线程调用 Icon.run（见 Icon.run 文档）；自定义 setup 必须设置 icon.visible=True，否则托盘始终隐藏。
    Tk 在独立线程运行 mainloop，与托盘消息循环分离；退出通过队列通知 Tk 线程。
    """

    def __init__(self) -> None:
        self._config = cfgmod.load_config()
        self._event_queue: "queue.Queue[str]" = queue.Queue()
        self._root: Optional[tk.Tk] = None
        self._tk_ready = threading.Event()

        self._controller = TimerController(
            self._config,
            on_rest_required=self._enqueue_rest,
        )
        self._listener = InputListener(self._controller)
        self._icon: Optional[pystray.Icon] = None
        self._rest_active = False

    def _enqueue_rest(self) -> None:
        """由 Timer 线程调用：线程安全地请求 Tk 线程弹出休息窗。"""
        self._event_queue.put("rest")

    def _poll_queue(self) -> None:
        """Tk 线程内周期性拉取队列（休息请求 / 退出）。"""
        root = self._root
        if root is None:
            return
        try:
            while True:
                msg = self._event_queue.get_nowait()
                if msg == "rest":
                    self._open_rest_if_needed()
                elif msg == "quit":
                    root.quit()
                    return
        except queue.Empty:
            pass
        root.after(200, self._poll_queue)

    def _open_rest_if_needed(self) -> None:
        """若尚无休息窗口，则创建全屏休息并通知控制器进入休息态。"""
        if self._rest_active or self._root is None:
            return
        self._rest_active = True
        self._controller.enter_rest()
        duration = int(self._config.get("rest_duration_sec", 20))
        rw = RestWindow(self._root, duration_sec=duration, on_complete=self._on_rest_done)
        rw.show()

    def _on_rest_done(self) -> None:
        """休息结束：恢复计时。"""
        self._rest_active = False
        self._controller.leave_rest()

    def _quit(self, icon: pystray.Icon) -> None:
        """退出：停止监听与计时；通知 Tk 线程结束；停止托盘主循环。"""
        self._listener.stop()
        self._controller.stop()
        try:
            self._event_queue.put("quit", block=False)
        except queue.Full:
            pass
        icon.stop()

    def _toggle_autostart(self, icon: pystray.Icon, _item: object) -> None:
        """切换当前用户登录自启动（注册表 Run），无控制台用 pythonw。"""
        autostart.set_enabled(not autostart.is_enabled())
        icon.update_menu()

    def _tray_setup(self, icon: pystray.Icon) -> None:
        """
        托盘消息循环就绪后，在 pystray 的 setup 线程中调用。
        必须设置 icon.visible = True，否则图标保持隐藏（库默认行为）。
        """
        self._listener.start()
        self._controller.start()
        icon.visible = True

    def _run_tk_loop(self) -> None:
        """在同一线程内创建 Tk 并 mainloop（Tk 要求创建与 mainloop 同线程）。"""
        self._root = tk.Tk()
        self._root.withdraw()
        self._root.title("eyeprotect")
        self._tk_ready.set()
        self._root.after(100, self._poll_queue)
        self._root.mainloop()

    def run(self) -> None:
        """主线程阻塞于 Icon.run；Tk 在子线程。"""
        image = _create_tray_image()
        menu_entries: list[pystray.MenuItem] = []
        if autostart.supported():
            menu_entries.append(
                pystray.MenuItem(
                    "开机自启动",
                    lambda ic, it: self._toggle_autostart(ic, it),
                    checked=lambda it: autostart.is_enabled(),
                )
            )
        menu_entries.append(pystray.MenuItem("退出", lambda icon, item: self._quit(icon)))
        menu = pystray.Menu(*menu_entries)
        self._icon = pystray.Icon("eyeprotect", image, "爱眼休息", menu)

        tk_thread = threading.Thread(target=self._run_tk_loop, name="tk", daemon=False)
        tk_thread.start()
        if not self._tk_ready.wait(timeout=30.0):
            raise RuntimeError("Tk 初始化超时，无法启动界面线程")

        assert self._icon is not None
        self._icon.run(setup=self._tray_setup)

        self._listener.stop()
        self._controller.stop()
        try:
            self._event_queue.put("quit", block=False)
        except queue.Full:
            pass
        tk_thread.join(timeout=15.0)


def main() -> None:
    EyeProtectApp().run()


if __name__ == "__main__":
    main()
