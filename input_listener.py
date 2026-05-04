# -*- coding: utf-8 -*-
"""键鼠监听：全局回调中通知 TimerController 重置空闲计时（线程安全）。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from pynput import keyboard, mouse

if TYPE_CHECKING:
    from timer_controller import TimerController


class InputListener:
    """
    使用 pynput 注册鼠标、键盘监听器；任意事件触发时调用 controller.reset_idle_timer()。
    start() 非阻塞启动后台线程；stop() 停止监听。
    """

    def __init__(self, controller: "TimerController") -> None:
        self._controller = controller
        self._mouse_listener: Optional[mouse.Listener] = None
        self._key_listener: Optional[keyboard.Listener] = None

    def _on_activity(self, *_args: object, **_kwargs: object) -> None:
        """统一活动入口：转发至计时器。"""
        self._controller.reset_idle_timer()

    def start(self) -> None:
        """启动鼠标与键盘监听（若尚未启动）。"""
        if self._mouse_listener is not None:
            return
        self._mouse_listener = mouse.Listener(
            on_move=self._on_activity,
            on_click=self._on_activity,
            on_scroll=self._on_activity,
            suppress=False,
        )
        self._key_listener = keyboard.Listener(
            on_press=self._on_activity,
            on_release=self._on_activity,
            suppress=False,
        )
        self._mouse_listener.start()
        self._key_listener.start()

    def stop(self) -> None:
        """停止监听并释放资源。"""
        if self._mouse_listener is not None:
            self._mouse_listener.stop()
            self._mouse_listener = None
        if self._key_listener is not None:
            self._key_listener.stop()
            self._key_listener = None
