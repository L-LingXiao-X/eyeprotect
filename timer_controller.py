# -*- coding: utf-8 -*-
"""工作计时、空闲重置、触发休息；每秒自检（threading.Timer 链式调度）。"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, Optional


class TimerController:
    """
    管理「活跃工作」累计秒数：每秒 tick 一次。
    - 距上次键鼠事件超过 idle_reset_sec：清空累计（长时间离开）；
    - 超过 active_grace_sec 无事件：本秒不计入工作（人未在操作，暂停累计）；
    - 仅在有近期输入的秒上累加，达到 work_duration_sec 触发休息。
    start() 时会刷新「最后活动时间」，避免对象构造到真正启动之间的空白被算作一直在操作。
    """

    def __init__(
        self,
        config: Dict[str, Any],
        on_rest_required: Callable[[], None],
        lock: Optional[threading.Lock] = None,
    ) -> None:
        self._config = config
        self._on_rest_required = on_rest_required
        self._lock = lock or threading.Lock()
        self._last_activity: float = time.monotonic()
        self._accumulated_sec: int = 0
        self._in_rest: bool = False
        self._rest_pending: bool = False
        self._stopped: bool = False
        self._timer: Optional[threading.Timer] = None

    def reset_idle_timer(self) -> None:
        """任意键鼠活动时由 InputListener 调用：刷新最后活动时间。"""
        with self._lock:
            self._last_activity = time.monotonic()

    def enter_rest(self) -> None:
        """休息窗口已显示时调用：进入休息态，停止累计工作。"""
        with self._lock:
            self._rest_pending = False
            self._in_rest = True
            self._accumulated_sec = 0

    def leave_rest(self) -> None:
        """休息倒计时结束且窗口关闭后调用：恢复工作计时。"""
        with self._lock:
            self._in_rest = False
            self._last_activity = time.monotonic()

    def stop(self) -> None:
        """停止链式 Timer。"""
        with self._lock:
            self._stopped = True
            t = self._timer
            self._timer = None
        if t is not None:
            t.cancel()

    def start(self) -> None:
        """启动每秒自检（若尚未启动且未 stop）；从启动时刻起算空闲，避免误计。"""
        self.reset_idle_timer()
        with self._lock:
            if self._stopped:
                return
            if self._timer is not None and self._timer.is_alive():
                return
        self._schedule_tick()

    def _schedule_tick(self) -> None:
        """调度下一次 1 秒后 tick。"""
        with self._lock:
            if self._stopped:
                return
            self._timer = threading.Timer(1.0, self._tick_and_reschedule)
            self._timer.daemon = True
            self._timer.start()

    def _tick_and_reschedule(self) -> None:
        """Timer 回调：执行一次 tick 并链式安排下一秒。"""
        try:
            self._tick_once()
        finally:
            self._schedule_tick()

    def _tick_once(self) -> None:
        """单秒逻辑；在锁内读取状态，回调在锁外执行以免死锁。"""
        callback: Optional[Callable[[], None]] = None
        work_limit = int(self._config.get("work_duration_sec", 20 * 60))
        idle_reset = float(self._config.get("idle_reset_sec", 60))
        active_grace = float(self._config.get("active_grace_sec", 5.0))

        with self._lock:
            if self._stopped or self._in_rest:
                return
            if self._rest_pending:
                return
            now = time.monotonic()
            idle_for = now - self._last_activity
            if idle_for > idle_reset:
                self._accumulated_sec = 0
                return
            if idle_for > active_grace:
                return
            self._accumulated_sec += 1
            if self._accumulated_sec >= work_limit:
                self._rest_pending = True
                callback = self._on_rest_required

        if callback is not None:
            callback()
