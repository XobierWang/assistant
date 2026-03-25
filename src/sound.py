"""负责提示音播放的模块。"""

from __future__ import annotations

import threading
from pathlib import Path


def _resolve_path(sound_path_text: str) -> Path:
    """把相对路径转换成项目根目录下的绝对路径。"""
    project_root = Path(__file__).resolve().parent.parent
    return (project_root / sound_path_text).resolve()


def _safe_import_playsound():
    """延迟导入 playsound，避免缺依赖时主程序崩溃。"""
    try:
        from playsound import playsound  # type: ignore
    except Exception:
        return None
    return playsound


def play_once(sound_path_text: str) -> bool:
    """播放一次音频；成功返回 True，失败返回 False。"""
    playsound = _safe_import_playsound()
    if playsound is None:
        print("温馨提示：未检测到 playsound 库，暂时无法播放提示音。")
        return False

    sound_path = _resolve_path(sound_path_text)
    if not sound_path.exists():
        print(f"温馨提示：未找到提示音文件，路径为 {sound_path}")
        return False

    try:
        playsound(str(sound_path))
        return True
    except Exception as error:
        print(f"温馨提示：提示音播放失败（{error}），程序会继续运行。")
        return False


class AlertLoopPlayer:
    """提醒音循环播放器（直到收到停止信号）。"""

    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def play_alert_until_stopped(self, sound_path_text: str) -> bool:
        """启动循环播放线程；若无法播放则返回 False。"""
        if self._thread is not None and self._thread.is_alive():
            return True

        playsound = _safe_import_playsound()
        if playsound is None:
            print("温馨提示：未检测到 playsound 库，提醒弹窗将以静音方式显示。")
            return False

        sound_path = _resolve_path(sound_path_text)
        if not sound_path.exists():
            print(f"温馨提示：未找到提醒音文件，路径为 {sound_path}，将以静音方式提醒。")
            return False

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop_playback,
            args=(playsound, sound_path),
            daemon=True,
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        """停止循环播放。"""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

    def _loop_playback(self, playsound, sound_path: Path) -> None:
        while not self._stop_event.is_set():
            try:
                playsound(str(sound_path))
            except Exception as error:
                print(f"温馨提示：循环提醒音播放失败（{error}）。")
                break
