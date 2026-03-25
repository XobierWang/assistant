"""系统托盘模块：负责托盘图标、点击切换界面、退出程序。"""

import threading
from pathlib import Path
from typing import Callable

import pystray
from PIL import Image


class TrayApp:
    """系统托盘控制器。"""

    def __init__(
        self,
        config: dict,
        on_toggle: Callable[[], None],
        on_exit: Callable[[], None],
    ) -> None:
        self._config = config
        self._on_toggle = on_toggle
        self._on_exit = on_exit
        self._icon: pystray.Icon | None = None
        self._title_base = "My AI Helper"
        self._countdown_text = ""
        self._lock = threading.Lock()
        self._used_fallback_icon = False

    def _resolve_icon_path(self) -> Path:
        """从配置中解析托盘图标路径。"""
        # 优先读取 tray_icon_path；兼容旧字段 tray.icon_path。
        tray_icon_path = self._config.get("tray_icon_path")
        if tray_icon_path is None:
            tray_icon_path = self._config.get("tray", {}).get("icon_path", "assets/tray_icon.png")

        project_root = Path(__file__).resolve().parent.parent
        return (project_root / tray_icon_path).resolve()

    def _load_icon_image(self) -> Image.Image:
        """加载托盘图标图片；如果文件缺失，使用默认占位图。"""
        icon_path = self._resolve_icon_path()
        if icon_path.exists():
            return Image.open(icon_path)

        # 回退到一个纯色占位图，防止托盘启动失败。
        self._used_fallback_icon = True
        return Image.new("RGB", (32, 32), color=(46, 125, 255))

    def _handle_toggle(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        """左键（默认动作）触发：切换主界面显示/隐藏。"""
        del icon, item
        self._on_toggle()

    def _handle_exit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        """点击右键菜单“退出”后，安全关闭程序。"""
        del item
        self._on_exit()
        icon.stop()

    def run(self) -> None:
        """启动托盘事件循环（阻塞模式）。"""
        self._ensure_icon_created()
        assert self._icon is not None
        self._icon.run()

    def run_detached(self) -> None:
        """以非阻塞模式启动托盘，适合与 Qt 主循环共存。"""
        self._ensure_icon_created()
        assert self._icon is not None
        self._icon.run_detached()

    def _ensure_icon_created(self) -> None:
        """只创建一次托盘图标对象。"""
        if self._icon is not None:
            return

        image = self._load_icon_image()
        menu = pystray.Menu(
            # 默认菜单项在 Windows 上可作为左键动作触发；这里隐藏它，
            # 让右键菜单保持简洁，同时保留“左键切换主界面”行为。
            pystray.MenuItem("切换主界面", self._handle_toggle, default=True, visible=False),
            pystray.MenuItem("显示/隐藏主界面", self._handle_toggle),
            pystray.MenuItem("退出", self._handle_exit),
        )
        self._icon = pystray.Icon("my_ai_helper", image, self._build_title(), menu)
        if self._used_fallback_icon:
            self._icon.notify("未找到 tray_icon.png，已改用默认托盘图标。")

    def _build_title(self) -> str:
        with self._lock:
            if not self._countdown_text:
                return self._title_base
            return f"{self._title_base} | {self._countdown_text}"

    def update_countdown(self, text: str) -> None:
        """更新托盘标题中的倒计时文字（平台受限时可能仅作为提示文本显示）。"""
        with self._lock:
            self._countdown_text = text.strip()

        if self._icon is not None:
            self._icon.title = self._build_title()

    def stop(self) -> None:
        """外部请求停止托盘。"""
        if self._icon is not None:
            self._icon.stop()
