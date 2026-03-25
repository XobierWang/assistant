"""定时调度模块：早晨规划、晚间日志、随机提醒。"""

from __future__ import annotations

import random
import threading
import time
from datetime import datetime, timedelta
from typing import Callable

import schedule


class SchedulerBridge:
    """后台调度桥接器，回调由上层转发到 Qt 主线程。"""

    def __init__(
        self,
        config: dict,
        on_morning_plan: Callable[[], None],
        on_evening_log: Callable[[], None],
        on_alert: Callable[[str], None],
    ) -> None:
        self._config = config
        self._on_morning_plan = on_morning_plan
        self._on_evening_log = on_evening_log
        self._on_alert = on_alert

        self._scheduler = schedule.Scheduler()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._next_random_fire: datetime | None = None
        self._random_session_end: datetime | None = None
        self._random_enabled = bool(self._config.get("random_sound", {}).get("enabled", True))

        self._register_jobs()

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

    def get_next_fire_datetime(self) -> datetime | None:
        """返回下一个触发时间（固定任务 + 随机提醒中的最早值）。"""
        now = datetime.now()
        candidates: list[datetime] = []

        schedule_cfg = self._config.get("schedule", {})
        for key in ("morning_plan_time", "evening_log_time"):
            task_time = schedule_cfg.get(key)
            next_time = _next_daily_datetime(task_time, now)
            if next_time is not None:
                candidates.append(next_time)

        with self._lock:
            if self._next_random_fire is not None:
                candidates.append(self._next_random_fire)

        if not candidates:
            return None
        return min(candidates)

    def is_random_sound_running(self) -> bool:
        """返回随机提醒是否处于启用状态。"""
        with self._lock:
            return self._random_enabled

    def get_random_session_remaining_seconds(self) -> int | None:
        """返回随机提醒会话剩余秒数；None 表示未设置会话时长。"""
        with self._lock:
            if not self._random_enabled:
                return 0
            if self._random_session_end is None:
                return None

            remaining = int((self._random_session_end - datetime.now()).total_seconds())
            return max(0, remaining)

    def start_random_sound(self) -> None:
        """开启随机提醒，并立即生成下一次触发时间。"""
        with self._lock:
            self._random_enabled = True
            self._next_random_fire = self._build_next_random_fire(datetime.now())
            self._random_session_end = self._build_session_end(datetime.now())

    def stop_random_sound(self) -> None:
        """停止随机提醒，并清空下一次触发时间。"""
        with self._lock:
            self._random_enabled = False
            self._next_random_fire = None
            self._random_session_end = None

    def reload_config(self, config: dict) -> None:
        """热更新配置并重建调度任务，不需要重启程序。"""
        with self._lock:
            self._config = config
            self._random_enabled = bool(self._config.get("random_sound", {}).get("enabled", True))
            self._scheduler.clear()
            self._register_jobs()

    def _register_jobs(self) -> None:
        schedule_cfg = self._config.get("schedule", {})
        morning_time = schedule_cfg.get("morning_plan_time")
        evening_time = schedule_cfg.get("evening_log_time")

        if _is_valid_hhmm(morning_time):
            self._scheduler.every().day.at(morning_time).do(self._fire_morning_plan)
        else:
            print(f"温馨提示：morning_plan_time 配置非法（{morning_time}），已跳过。")

        if _is_valid_hhmm(evening_time):
            self._scheduler.every().day.at(evening_time).do(self._fire_evening_log)
        else:
            print(f"温馨提示：evening_log_time 配置非法（{evening_time}），已跳过。")

        if self._random_enabled:
            now = datetime.now()
            self._next_random_fire = self._build_next_random_fire(now)
            self._random_session_end = self._build_session_end(now)
        else:
            self._next_random_fire = None
            self._random_session_end = None

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                self._scheduler.run_pending()
            self._check_random_sound()
            time.sleep(1)

    def _check_random_sound(self) -> None:
        now = datetime.now()
        should_fire = False
        with self._lock:
            if not self._random_enabled:
                return

            # 会话倒计时结束后自动停止随机提醒。
            if self._random_session_end is not None and now >= self._random_session_end:
                self._random_enabled = False
                self._next_random_fire = None
                self._random_session_end = None
                return

            if self._next_random_fire is not None and now >= self._next_random_fire:
                should_fire = True
                self._next_random_fire = self._build_next_random_fire(now)

        if should_fire:
            self._on_alert("random_sound")

    def _build_next_random_fire(self, from_time: datetime) -> datetime:
        random_cfg = self._config.get("random_sound", {})
        min_minutes = random_cfg.get("min_interval_minutes", 45)
        max_minutes = random_cfg.get("max_interval_minutes", 45)

        try:
            min_minutes = int(min_minutes)
            max_minutes = int(max_minutes)
        except (TypeError, ValueError):
            min_minutes = 45
            max_minutes = 45

        if min_minutes <= 0 or max_minutes <= 0 or min_minutes > max_minutes:
            min_minutes = 45
            max_minutes = 45

        interval = random.randint(min_minutes, max_minutes)
        return from_time + timedelta(minutes=interval)

    def _build_session_end(self, from_time: datetime) -> datetime | None:
        """根据配置生成随机提醒会话结束时间。"""
        random_cfg = self._config.get("random_sound", {})
        duration_minutes = random_cfg.get("session_duration_minutes", 0)
        try:
            duration_minutes = int(duration_minutes)
        except (TypeError, ValueError):
            duration_minutes = 0

        if duration_minutes <= 0:
            return None
        return from_time + timedelta(minutes=duration_minutes)

    def _fire_morning_plan(self):
        # 早晨固定时间只弹“日规划输入窗”，不走提醒确认弹窗。
        self._on_morning_plan()
        return schedule.CancelJob if self._stop_event.is_set() else None

    def _fire_evening_log(self):
        # 晚间固定时间只弹“日志收集窗”，不走提醒确认弹窗。
        self._on_evening_log()
        return schedule.CancelJob if self._stop_event.is_set() else None


def _is_valid_hhmm(time_text: str | None) -> bool:
    if not isinstance(time_text, str):
        return False
    try:
        datetime.strptime(time_text, "%H:%M")
        return True
    except ValueError:
        return False


def _next_daily_datetime(time_text: str | None, now: datetime) -> datetime | None:
    if not _is_valid_hhmm(time_text):
        return None

    parsed = datetime.strptime(time_text, "%H:%M")
    candidate = now.replace(hour=parsed.hour, minute=parsed.minute, second=0, microsecond=0)
    if candidate < now:
        candidate = candidate + timedelta(days=1)
    return candidate
