"""负责界面交互的模块。"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from PyQt5.QtCore import QObject, QPoint, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QColorDialog,
    QDialog,
    QFormLayout,
    QFrame,
    QFontComboBox,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.sound import play_once
from src.storage import (
    append_runtime_log,
    end_random_session,
    list_recent_log_dates,
    list_recent_plan_dates,
    list_recent_session_stat_dates,
    load_log_for_date,
    load_plan_for_date,
    load_session_stats_for_date,
    overwrite_today_plan_tasks,
    save_config,
    save_log,
    save_plan,
    start_random_session,
)


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_text() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _format_seconds_as_hhmmss(seconds: int | None) -> str:
    if not isinstance(seconds, int) or seconds < 0:
        return "--:--:--"
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _format_seconds_as_human(seconds: int | None) -> str:
    if not isinstance(seconds, int) or seconds < 0:
        return "0min"
    total_minutes = int(round(seconds / 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours <= 0:
        return f"{minutes}min"
    return f"{hours}h{minutes:02d}min"


def _build_plan_payload(content: str) -> dict:
    now = _now_text()
    today = _today_text()
    return {
        "date": today,
        "create_time": now,
        "update_time": now,
        "create_device": "desktop",
        "tasks": [
            {
                "task_id": f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "time": "",
                "content": content,
                "need_remind": False,
                "status": "pending",
                "ext": {},
            }
        ],
        "ext": {},
    }


def _build_log_payload(completed: str, problems: str, tomorrow_plan: str, mood_score: int) -> dict:
    now = _now_text()
    today = _today_text()
    return {
        "date": today,
        "create_time": now,
        "update_time": now,
        "create_device": "desktop",
        "completed": [completed.strip()] if completed.strip() else [],
        "problems": [problems.strip()] if problems.strip() else [],
        "tomorrow_plan": [tomorrow_plan.strip()] if tomorrow_plan.strip() else [],
        "mood_score": mood_score,
        "is_synced": False,
        "ext": {},
    }


def _default_importance_colors() -> dict[int, str]:
    """更深的蓝绿色默认色板。"""
    return {
        1: "#7FD8C7",
        2: "#4FCBB7",
        3: "#26B7A6",
        4: "#149A93",
        5: "#0C6F78",
    }


def _normalize_importance_colors(raw: dict | None) -> dict[int, str]:
    defaults = _default_importance_colors()
    if not isinstance(raw, dict):
        return defaults
    normalized = dict(defaults)
    for level in range(1, 6):
        value = raw.get(str(level), raw.get(level))
        if isinstance(value, str) and value.strip():
            normalized[level] = value.strip()
    return normalized


def _theme_palettes() -> dict[str, dict]:
    """主题色板：每套都包含浅色/深色 token 与重要度配色。"""
    return {
        "sky_blue": {
            "name": "浅蓝",
            "importance": {1: "#A8D1F5", 2: "#79B7EA", 3: "#4A9CDE", 4: "#2C82CC", 5: "#1D67AE"},
            "light": {
                "bg": "#EEF3FA",
                "card": "#FFFFFF",
                "text": "#2E4057",
                "subtext": "#6C7F96",
                "border": "#D6E3F0",
                "primary": "#2F8FD8",
                "primary_hover": "#247EC4",
                "input_bg": "#F8FBFF",
                "chip_bg": "#EAF3FB",
            },
            "dark": {
                "bg": "#1D2632",
                "card": "#263444",
                "text": "#E3ECF6",
                "subtext": "#A9BACE",
                "border": "#3A4B60",
                "primary": "#4C9FE0",
                "primary_hover": "#3E90D2",
                "input_bg": "#2D3C4D",
                "chip_bg": "#334457",
            },
        },
        "mint_green": {
            "name": "青绿",
            "importance": {1: "#9EE6D8", 2: "#6ED9C4", 3: "#3DCDB1", 4: "#23B79C", 5: "#148A77"},
            "light": {
                "bg": "#EEF9F5",
                "card": "#FFFFFF",
                "text": "#264C45",
                "subtext": "#6F948B",
                "border": "#D2EDE5",
                "primary": "#31B496",
                "primary_hover": "#25A286",
                "input_bg": "#F7FFFC",
                "chip_bg": "#E6F7F2",
            },
            "dark": {
                "bg": "#1F2E2B",
                "card": "#273A36",
                "text": "#E2F1ED",
                "subtext": "#A8C5BE",
                "border": "#3A5650",
                "primary": "#44C0A5",
                "primary_hover": "#33AF95",
                "input_bg": "#2E433E",
                "chip_bg": "#344B46",
            },
        },
        "lavender": {
            "name": "紫灰",
            "importance": {1: "#CABFE8", 2: "#B19AD8", 3: "#9777C6", 4: "#805DB4", 5: "#62448F"},
            "light": {
                "bg": "#F3F1FA",
                "card": "#FFFFFF",
                "text": "#3E3657",
                "subtext": "#7A7398",
                "border": "#E0DCF0",
                "primary": "#7E67C2",
                "primary_hover": "#6D56B2",
                "input_bg": "#FAF9FF",
                "chip_bg": "#EEEAF8",
            },
            "dark": {
                "bg": "#252235",
                "card": "#302C45",
                "text": "#EBE7F8",
                "subtext": "#B6ADD4",
                "border": "#454061",
                "primary": "#9279D4",
                "primary_hover": "#846BC8",
                "input_bg": "#373351",
                "chip_bg": "#3F3A5B",
            },
        },
        "sand_beige": {
            "name": "米棕",
            "importance": {1: "#E8D7BF", 2: "#D9BE9C", 3: "#C8A47B", 4: "#B2875D", 5: "#8E6743"},
            "light": {
                "bg": "#F8F4EE",
                "card": "#FFFFFF",
                "text": "#4D3F35",
                "subtext": "#8A7A6E",
                "border": "#E8DDD1",
                "primary": "#B8895F",
                "primary_hover": "#A6774E",
                "input_bg": "#FFFDF9",
                "chip_bg": "#F6EFE6",
            },
            "dark": {
                "bg": "#2D2621",
                "card": "#3A302A",
                "text": "#F2E8DE",
                "subtext": "#C5B3A2",
                "border": "#55463D",
                "primary": "#CA9A6F",
                "primary_hover": "#B9875E",
                "input_bg": "#43372F",
                "chip_bg": "#4A3D34",
            },
        },
    }


def _resolve_theme_mode(configured_mode: str) -> str:
    mode = configured_mode if configured_mode in {"auto", "light", "dark"} else "light"
    if mode != "auto":
        return mode

    app = QApplication.instance()
    if app is None:
        return "light"
    window_color = app.palette().window().color()
    return "dark" if window_color.lightness() < 128 else "light"


class PlanDialog(QDialog):
    """日规划输入弹窗。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("日规划")
        self.setModal(True)
        self.resize(560, 420)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        layout.addWidget(QLabel(f"日期：{_today_text()}"))
        layout.addWidget(QLabel("请输入今日规划："))

        self.plan_input = QTextEdit()
        self.plan_input.setPlaceholderText("例如：09:30 完成功能联调，14:00 复盘问题...")
        layout.addWidget(self.plan_input)

        save_button = QPushButton("保存规划")
        save_button.clicked.connect(self._on_save_clicked)
        layout.addWidget(save_button)
        self.setLayout(layout)

    def _on_save_clicked(self) -> None:
        content = self.plan_input.toPlainText().strip()
        if not content:
            QMessageBox.information(self, "提示", "请输入规划内容后再保存。")
            return
        try:
            save_plan(_build_plan_payload(content))
        except Exception as error:
            QMessageBox.warning(self, "保存失败", f"保存失败，请重试。\n错误：{error}")
            return
        self.accept()


class EveningLogDialog(QDialog):
    """晚间日志收集弹窗（四字段）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("晚间日志")
        self.setModal(True)
        self.resize(640, 520)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        form_layout = QFormLayout()
        self.completed_input = QTextEdit()
        self.problems_input = QTextEdit()
        self.tomorrow_input = QTextEdit()
        self.mood_input = QSpinBox()
        self.mood_input.setRange(1, 5)
        self.mood_input.setValue(5)

        self.completed_input.setPlaceholderText("今天完成了什么")
        self.problems_input.setPlaceholderText("遇到了什么问题")
        self.tomorrow_input.setPlaceholderText("明天计划做什么")

        form_layout.addRow("完成事项", self.completed_input)
        form_layout.addRow("遇到问题", self.problems_input)
        form_layout.addRow("明日计划", self.tomorrow_input)
        form_layout.addRow("心情评分(1-5)", self.mood_input)

        history_button = QPushButton("查看历史晚间汇报（大窗口）")
        history_button.clicked.connect(self._open_history_dialog)
        save_button = QPushButton("保存日志")
        save_button.clicked.connect(self._on_save_clicked)
        form_layout.addRow(history_button)
        form_layout.addRow(save_button)
        layout.addLayout(form_layout)
        self.setLayout(layout)

    def _on_save_clicked(self) -> None:
        try:
            payload = _build_log_payload(
                completed=self.completed_input.toPlainText(),
                problems=self.problems_input.toPlainText(),
                tomorrow_plan=self.tomorrow_input.toPlainText(),
                mood_score=self.mood_input.value(),
            )
            save_log(payload)
        except Exception as error:
            QMessageBox.warning(self, "保存失败", f"日志保存失败，请重试。\n错误：{error}")
            return
        self.accept()

    def _open_history_dialog(self) -> None:
        dialog = LogHistoryDialog(self)
        dialog.exec_()


class LogHistoryDialog(QDialog):
    """晚间汇报历史大窗口：用于查看更长内容。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("历史晚间汇报")
        self.setModal(True)
        self.resize(980, 760)
        self._build_ui()
        self._refresh_history_logs()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        desc = QLabel("点击左侧日期查看详情（大窗口可显示至少 20 行）。")
        desc.setStyleSheet("color: #4E5969;")
        layout.addWidget(desc)

        self.log_history_list = QListWidget()
        self.log_history_list.itemClicked.connect(self._on_history_log_clicked)
        self.log_history_preview = QTextEdit()
        self.log_history_preview.setReadOnly(True)
        self.log_history_preview.setMinimumHeight(520)
        self.log_history_preview.setPlaceholderText("点击左侧日期查看历史晚间汇报")

        history_row = QHBoxLayout()
        history_row.addWidget(self.log_history_list, 1)
        history_row.addWidget(self.log_history_preview, 3)
        layout.addLayout(history_row)
        self.setLayout(layout)

    def _refresh_history_logs(self) -> None:
        self.log_history_list.clear()
        for date_text in list_recent_log_dates(limit=90):
            self.log_history_list.addItem(QListWidgetItem(date_text))

        if self.log_history_list.count() > 0:
            self.log_history_list.setCurrentRow(0)
            self._on_history_log_clicked(self.log_history_list.item(0))

    def _on_history_log_clicked(self, item: QListWidgetItem) -> None:
        date_text = item.text().strip()
        doc = load_log_for_date(date_text)
        if not doc:
            self.log_history_preview.setPlainText("暂无数据。")
            return

        completed_list = doc.get("completed") if isinstance(doc.get("completed"), list) else []
        problems_list = doc.get("problems") if isinstance(doc.get("problems"), list) else []
        tomorrow_list = doc.get("tomorrow_plan") if isinstance(doc.get("tomorrow_plan"), list) else []
        mood_score = doc.get("mood_score", "-")

        def _to_lines(title: str, items: list) -> list[str]:
            if not items:
                return [f"{title}：无"]
            lines = [f"{title}："]
            for index, value in enumerate(items, start=1):
                lines.append(f"{index}. {value}")
            return lines

        content_lines = [f"日期：{date_text}", f"心情评分：{mood_score}"]
        content_lines.extend(_to_lines("完成事项", completed_list))
        content_lines.extend(_to_lines("遇到问题", problems_list))
        content_lines.extend(_to_lines("明日计划", tomorrow_list))
        self.log_history_preview.setPlainText("\n".join(content_lines))


class PlanHistoryDialog(QDialog):
    """历史规划大窗口（从首页跳转查看，不在首页直显）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("历史规划")
        self.setModal(True)
        self.resize(980, 760)
        self._build_ui()
        self._refresh_history_plans()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        self.plan_history_list = QListWidget()
        self.plan_history_list.itemClicked.connect(self._on_history_plan_clicked)
        self.plan_history_preview = QTextEdit()
        self.plan_history_preview.setReadOnly(True)
        self.plan_history_preview.setMinimumHeight(520)
        self.plan_history_preview.setPlaceholderText("点击左侧日期查看历史规划")

        row = QHBoxLayout()
        row.addWidget(self.plan_history_list, 1)
        row.addWidget(self.plan_history_preview, 3)
        layout.addLayout(row)
        self.setLayout(layout)

    def _refresh_history_plans(self) -> None:
        self.plan_history_list.clear()
        for date_text in list_recent_plan_dates(limit=90):
            self.plan_history_list.addItem(QListWidgetItem(date_text))
        if self.plan_history_list.count() > 0:
            self.plan_history_list.setCurrentRow(0)
            self._on_history_plan_clicked(self.plan_history_list.item(0))

    def _on_history_plan_clicked(self, item: QListWidgetItem) -> None:
        date_text = item.text().strip()
        doc = load_plan_for_date(date_text)
        if not doc:
            self.plan_history_preview.setPlainText("暂无数据。")
            return

        tasks = doc.get("tasks") if isinstance(doc.get("tasks"), list) else []
        lines = [f"日期：{date_text}"]
        if not tasks:
            lines.append("（无任务）")
        for index, task in enumerate(tasks, start=1):
            content = str(task.get("content", "")).strip()
            status = str(task.get("status", "pending"))
            importance = 3
            ext = task.get("ext")
            if isinstance(ext, dict):
                importance = int(ext.get("importance", 3))
            lines.append(f"{index}. [{status}] 重要度{importance} - {content}")
        self.plan_history_preview.setPlainText("\n".join(lines))


class AppearanceSettingsDialog(QDialog):
    """外观设置弹窗：主题模式、色板、字体与缩放。"""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self._window = window
        self._palette_buttons: dict[str, QPushButton] = {}
        self.setWindowTitle("外观设置")
        self.setModal(True)
        self.resize(920, 620)
        self._build_ui()
        self._sync_from_config()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        title = QLabel("主题")
        title.setStyleSheet("font-size: 28px; font-weight: 700;")
        layout.addWidget(title)

        # 主题模式
        mode_label = QLabel("主题模式")
        mode_label.setStyleSheet("font-size: 18px; font-weight: 600;")
        layout.addWidget(mode_label)
        mode_row = QHBoxLayout()
        self.mode_auto_button = QPushButton("自动")
        self.mode_light_button = QPushButton("浅色")
        self.mode_dark_button = QPushButton("深色")
        self.mode_auto_button.clicked.connect(lambda: self._set_mode("auto"))
        self.mode_light_button.clicked.connect(lambda: self._set_mode("light"))
        self.mode_dark_button.clicked.connect(lambda: self._set_mode("dark"))
        mode_row.addWidget(self.mode_auto_button)
        mode_row.addWidget(self.mode_light_button)
        mode_row.addWidget(self.mode_dark_button)
        layout.addLayout(mode_row)

        # 主题色板
        palette_label = QLabel("主题色彩")
        palette_label.setStyleSheet("font-size: 18px; font-weight: 600;")
        layout.addWidget(palette_label)
        palette_row = QHBoxLayout()
        for key, meta in _theme_palettes().items():
            button = QPushButton(meta["name"])
            button.setFixedSize(120, 58)
            button.clicked.connect(lambda _, k=key: self._set_palette(k))
            self._palette_buttons[key] = button
            palette_row.addWidget(button)
        layout.addLayout(palette_row)

        # 重要度颜色自定义
        custom_color_label = QLabel("重要度颜色")
        custom_color_label.setStyleSheet("font-size: 18px; font-weight: 600;")
        layout.addWidget(custom_color_label)
        color_row = QHBoxLayout()
        self.color_level_combo = QComboBox()
        self.color_level_combo.addItems(["重要度1", "重要度2", "重要度3", "重要度4", "重要度5"])
        choose_color_button = QPushButton("修改该级颜色")
        choose_color_button.clicked.connect(self._on_choose_importance_color)
        reset_colors_button = QPushButton("恢复该主题默认重要度")
        reset_colors_button.clicked.connect(self._on_reset_importance_colors)
        color_row.addWidget(self.color_level_combo)
        color_row.addWidget(choose_color_button)
        color_row.addWidget(reset_colors_button)
        layout.addLayout(color_row)

        # 深色增强
        self.pure_black_checkbox = QCheckBox("纯黑模式（仅深色模式生效）")
        self.pure_black_checkbox.toggled.connect(self._on_pure_black_toggled)
        layout.addWidget(self.pure_black_checkbox)

        # 字体与文本缩放
        font_label = QLabel("字体与文本缩放")
        font_label.setStyleSheet("font-size: 18px; font-weight: 600;")
        layout.addWidget(font_label)
        font_row = QHBoxLayout()
        self.font_family_combo = QFontComboBox()
        self.font_family_combo.currentFontChanged.connect(self._on_apply_font_settings)
        self.scale_slider = QSlider(Qt.Horizontal)
        self.scale_slider.setRange(90, 130)
        self.scale_slider.setSingleStep(5)
        self.scale_slider.valueChanged.connect(self._on_scale_changed)
        self.scale_value_label = QLabel("100%")
        font_row.addWidget(self.font_family_combo, 2)
        font_row.addWidget(self.scale_slider, 3)
        font_row.addWidget(self.scale_value_label, 1)
        layout.addLayout(font_row)

        self.setLayout(layout)

    def _sync_from_config(self) -> None:
        ui_cfg = self._window._config.setdefault("ui", {})
        mode = str(ui_cfg.get("mode", "light"))
        palette_key = str(ui_cfg.get("palette", "sky_blue"))
        scale = int(ui_cfg.get("font_scale", 100))
        pure_black = bool(ui_cfg.get("pure_black", False))
        family = str(ui_cfg.get("font_family", "")).strip()

        self.scale_slider.blockSignals(True)
        self.font_family_combo.blockSignals(True)
        self.pure_black_checkbox.blockSignals(True)
        self._mark_mode_button(mode)
        self._mark_palette_button(palette_key)
        self.scale_slider.setValue(max(90, min(130, scale)))
        self.scale_value_label.setText(f"{self.scale_slider.value()}%")
        self.pure_black_checkbox.setChecked(pure_black)
        if family:
            self.font_family_combo.setCurrentFont(QFont(family))
        self.scale_slider.blockSignals(False)
        self.font_family_combo.blockSignals(False)
        self.pure_black_checkbox.blockSignals(False)

    def _mark_mode_button(self, mode: str) -> None:
        active_mode = mode if mode in {"auto", "light", "dark"} else "light"
        button_map = {
            "auto": self.mode_auto_button,
            "light": self.mode_light_button,
            "dark": self.mode_dark_button,
        }
        for key, button in button_map.items():
            if key == active_mode:
                button.setStyleSheet("background: #8EC4EC; color: #0E4D79; border: 1px solid #2B7DB6; border-radius: 12px;")
            else:
                button.setStyleSheet("")

    def _mark_palette_button(self, palette_key: str) -> None:
        palettes = _theme_palettes()
        for key, button in self._palette_buttons.items():
            meta = palettes[key]
            swatch = meta["light"]["primary"]
            if key == palette_key:
                button.setStyleSheet(
                    f"background: {swatch}; color: white; border: 2px solid #0F4B79; border-radius: 14px; font-weight: 700;"
                )
            else:
                button.setStyleSheet(
                    f"background: {swatch}; color: white; border: 1px solid #D0D7E2; border-radius: 14px;"
                )

    def _set_mode(self, mode: str) -> None:
        ui_cfg = self._window._config.setdefault("ui", {})
        ui_cfg["mode"] = mode
        self._mark_mode_button(mode)
        self._window.apply_ui_preferences(save=True)
        mode_text = {"auto": "自动", "light": "浅色", "dark": "深色"}.get(mode, mode)
        self._window._set_status(f"主题模式已切换为：{mode_text}")

    def _set_palette(self, palette_key: str) -> None:
        if palette_key not in _theme_palettes():
            return
        ui_cfg = self._window._config.setdefault("ui", {})
        ui_cfg["palette"] = palette_key
        # 换主题时同步一套默认重要度颜色，保证配色统一。
        ui_cfg["importance_colors"] = {
            str(k): v for k, v in _theme_palettes()[palette_key]["importance"].items()
        }
        self._mark_palette_button(palette_key)
        self._window.apply_ui_preferences(save=True)
        self._window._set_status(f"主题色板已切换为：{_theme_palettes()[palette_key]['name']}")

    def _on_choose_importance_color(self) -> None:
        level = self.color_level_combo.currentIndex() + 1
        current_colors = _normalize_importance_colors(self._window._config.get("ui", {}).get("importance_colors"))
        initial = QColor(current_colors.get(level, "#26B7A6"))
        color = QColorDialog.getColor(initial, self, f"选择重要度 {level} 颜色")
        if not color.isValid():
            return
        ui_cfg = self._window._config.setdefault("ui", {})
        colors = _normalize_importance_colors(ui_cfg.get("importance_colors"))
        colors[level] = color.name()
        ui_cfg["importance_colors"] = {str(k): v for k, v in colors.items()}
        self._window.apply_ui_preferences(save=True)
        self._window._set_status(f"重要度 {level} 颜色已更新。")

    def _on_reset_importance_colors(self) -> None:
        ui_cfg = self._window._config.setdefault("ui", {})
        palette_key = str(ui_cfg.get("palette", "sky_blue"))
        importance = _theme_palettes().get(palette_key, _theme_palettes()["sky_blue"])["importance"]
        ui_cfg["importance_colors"] = {str(k): v for k, v in importance.items()}
        self._window.apply_ui_preferences(save=True)
        self._window._set_status("已恢复当前主题默认重要度配色。")

    def _on_scale_changed(self, value: int) -> None:
        self.scale_value_label.setText(f"{value}%")
        self._on_apply_font_settings()

    def _on_pure_black_toggled(self, checked: bool) -> None:
        ui_cfg = self._window._config.setdefault("ui", {})
        ui_cfg["pure_black"] = checked
        self._window.apply_ui_preferences(save=True)

    def _on_apply_font_settings(self, *_args) -> None:
        ui_cfg = self._window._config.setdefault("ui", {})
        ui_cfg["font_scale"] = self.scale_slider.value()
        ui_cfg["font_family"] = self.font_family_combo.currentFont().family()
        self._window.apply_ui_preferences(save=True)
        self._window._set_status("字体与文本缩放已应用。")


class AlertConfirmDialog(QDialog):
    """置顶确认弹窗，仅允许“已确认”关闭。"""

    def __init__(self, message: str, topmost: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._confirmed = False
        self.setWindowTitle("提醒")
        self.setModal(True)
        if topmost:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        self.resize(420, 200)
        self._build_ui(message)

    def _build_ui(self, message: str) -> None:
        layout = QVBoxLayout()
        layout.addWidget(QLabel(message))
        confirm_button = QPushButton("已确认")
        confirm_button.clicked.connect(self._on_confirm_clicked)
        layout.addWidget(confirm_button)
        self.setLayout(layout)

    def _on_confirm_clicked(self) -> None:
        self._confirmed = True
        self.accept()

    def reject(self) -> None:
        # 屏蔽 Esc 与系统默认关闭行为，必须点击“已确认”。
        if self._confirmed:
            super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._confirmed:
            event.accept()
            return
        event.ignore()


class SessionStatsHistoryDialog(QDialog):
    """会话统计历史窗口：按日期查看当日汇总与会话明细。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("倒计时会话历史")
        self.setModal(True)
        self.resize(980, 760)
        self._build_ui()
        self._refresh_history()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        desc = QLabel("点击左侧日期查看当日会话次数、总时长与会话明细。")
        desc.setStyleSheet("color: #4E5969;")
        layout.addWidget(desc)

        self.history_date_list = QListWidget()
        self.history_date_list.itemClicked.connect(self._on_date_clicked)
        self.history_detail_preview = QTextEdit()
        self.history_detail_preview.setReadOnly(True)
        self.history_detail_preview.setMinimumHeight(520)
        self.history_detail_preview.setPlaceholderText("点击左侧日期查看会话统计详情")

        row = QHBoxLayout()
        row.addWidget(self.history_date_list, 1)
        row.addWidget(self.history_detail_preview, 3)
        layout.addLayout(row)
        self.setLayout(layout)

    def _refresh_history(self) -> None:
        self.history_date_list.clear()
        for date_text in list_recent_session_stat_dates(limit=90):
            self.history_date_list.addItem(QListWidgetItem(date_text))

        if self.history_date_list.count() > 0:
            self.history_date_list.setCurrentRow(0)
            self._on_date_clicked(self.history_date_list.item(0))

    def _on_date_clicked(self, item: QListWidgetItem) -> None:
        date_text = item.text().strip()
        doc = load_session_stats_for_date(date_text)
        if not doc:
            self.history_detail_preview.setPlainText("暂无数据。")
            return

        summary = doc.get("summary") if isinstance(doc.get("summary"), dict) else {}
        sessions = doc.get("sessions") if isinstance(doc.get("sessions"), list) else []
        target_minutes = int(summary.get("target_minutes", 0) or 0)
        target_text = f"{target_minutes}min" if target_minutes > 0 else "未设置"
        lines = [
            f"日期：{date_text}",
            f"目标时长：{target_text}",
            f"会话次数：{summary.get('session_count', 0)}",
            f"总计时长：{_format_seconds_as_hhmmss(summary.get('total_elapsed_seconds'))}",
            f"平均每次：{_format_seconds_as_hhmmss(summary.get('avg_elapsed_seconds'))}",
            f"完成率：{round(float(summary.get('completion_rate', 0.0)) * 100, 1)}%",
            f"最近结束：{summary.get('last_end_time', '--')}",
            "",
            "会话明细：",
        ]
        if not sessions:
            lines.append("（无会话）")
        else:
            for index, session in enumerate(sessions, start=1):
                if not isinstance(session, dict):
                    continue
                start_time = str(session.get("start_time", "--"))
                end_time = str(session.get("end_time", "--")).strip() or "--"
                elapsed_text = _format_seconds_as_hhmmss(session.get("elapsed_seconds"))
                end_reason = str(session.get("end_reason", "unknown"))
                lines.append(
                    f"{index}. {start_time} -> {end_time} | 时长 {elapsed_text} | 结束原因 {end_reason}"
                )
        self.history_detail_preview.setPlainText("\n".join(lines))


class SessionStatsPanelDialog(QDialog):
    """会话统计轻量面板：展示今日会话汇总并可跳转历史窗口。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("今日倒计时会话统计")
        self.setModal(True)
        self.resize(520, 420)
        self._build_ui()
        self._refresh_today_stats()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        self.summary_label = QLabel("加载中...")
        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet("font-size: 14px;")
        layout.addWidget(self.summary_label)

        layout.addWidget(QLabel("今日会话记录（最多展示 8 条）："))
        self.recent_sessions_preview = QTextEdit()
        self.recent_sessions_preview.setReadOnly(True)
        self.recent_sessions_preview.setMinimumHeight(220)
        layout.addWidget(self.recent_sessions_preview)

        button_row = QHBoxLayout()
        refresh_button = QPushButton("刷新")
        refresh_button.clicked.connect(self._refresh_today_stats)
        history_button = QPushButton("查看历史")
        history_button.clicked.connect(self._open_history_dialog)
        button_row.addWidget(refresh_button)
        button_row.addWidget(history_button)
        layout.addLayout(button_row)
        self.setLayout(layout)

    def _refresh_today_stats(self) -> None:
        today = _today_text()
        doc = load_session_stats_for_date(today)
        if not doc:
            self.summary_label.setText("今日暂无会话记录。\n会话次数：0\n总计时长：00:00:00")
            self.recent_sessions_preview.setPlainText("（无会话）")
            return

        summary = doc.get("summary") if isinstance(doc.get("summary"), dict) else {}
        sessions = doc.get("sessions") if isinstance(doc.get("sessions"), list) else []
        target_minutes = int(summary.get("target_minutes", 0) or 0)
        target_text = f"{target_minutes}min" if target_minutes > 0 else "未设置"
        summary_text = (
            f"日期：{today}\n"
            f"目标时长：{target_text}\n"
            f"会话次数：{summary.get('session_count', 0)}\n"
            f"平均每次：{_format_seconds_as_human(summary.get('avg_elapsed_seconds'))}\n"
            f"总计时长：{_format_seconds_as_human(summary.get('total_elapsed_seconds'))}"
        )
        self.summary_label.setText(summary_text)

        lines: list[str] = []
        recent_sessions = sessions[-8:] if len(sessions) > 8 else sessions
        for index, session in enumerate(recent_sessions, start=1):
            if not isinstance(session, dict):
                continue
            elapsed_text = _format_seconds_as_hhmmss(session.get("elapsed_seconds"))
            start_time = str(session.get("start_time", "--"))
            end_time = str(session.get("end_time", "--")).strip() or "--"
            end_reason = str(session.get("end_reason", "unknown"))
            lines.append(
                f"{index}. {start_time} -> {end_time} | {elapsed_text} | {end_reason}"
            )
        if not lines:
            lines.append("（无会话）")
        self.recent_sessions_preview.setPlainText("\n".join(lines))

    def _open_history_dialog(self) -> None:
        dialog = SessionStatsHistoryDialog(self)
        dialog.exec_()


class MiniTimerWidget(QWidget):
    """隐藏主界面后的悬浮小图标（可拖动、可恢复主界面）。"""

    def __init__(
        self,
        on_restore: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_open_stats: Callable[[], None],
    ) -> None:
        super().__init__()
        self._on_restore = on_restore
        self._on_toggle_pause = on_toggle_pause
        self._on_open_stats = on_open_stats
        self._dragging = False
        self._drag_position = QPoint()
        self._press_pos = QPoint()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(198, 92)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(20, 33, 61, 55))

        layout = QVBoxLayout()
        layout.setContentsMargins(8, 8, 8, 8)
        self.card = QFrame()
        self.card.setObjectName("miniCard")
        self.card.setGraphicsEffect(shadow)
        card_layout = QVBoxLayout()
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(4)
        title_row = QHBoxLayout()
        self.indicator = QLabel("●")
        self.indicator.setObjectName("miniIndicator")
        self.title_label = QLabel("提醒助手")
        self.title_label.setObjectName("miniTitle")
        self.stats_button = QPushButton("⏱")
        self.stats_button.setObjectName("statsButtonMini")
        self.stats_button.setToolTip("查看今日会话统计")
        self.stats_button.setFixedSize(28, 24)
        self.stats_button.clicked.connect(self._on_open_stats)
        self.pause_button = QPushButton("▲")
        self.pause_button.setObjectName("pauseButtonMini")
        self.pause_button.setToolTip("暂停/继续语音提醒")
        self.pause_button.setFixedSize(28, 24)
        self.pause_button.clicked.connect(self._on_toggle_pause)
        title_row.addWidget(self.indicator)
        title_row.addWidget(self.title_label)
        title_row.addStretch(1)
        title_row.addWidget(self.stats_button)
        title_row.addWidget(self.pause_button)
        self.countdown_label = QLabel("--:--:--")
        self.countdown_label.setObjectName("miniCountdown")
        self.subtitle_label = QLabel("点击卡片恢复主界面")
        self.subtitle_label.setObjectName("miniSubtext")
        card_layout.addLayout(title_row)
        card_layout.addWidget(self.countdown_label)
        card_layout.addWidget(self.subtitle_label)
        self.card.setLayout(card_layout)
        layout.addWidget(self.card)
        self.setLayout(layout)

    def update_countdown(self, text: str) -> None:
        self.countdown_label.setText(text)
        self.subtitle_label.setText("当前已暂停" if text == "已暂停" else "点击卡片恢复主界面")

    def set_pause_state(self, paused: bool) -> None:
        self.pause_button.setText("▶" if paused else "▲")
        self.pause_button.setToolTip("继续语音提醒" if paused else "暂停语音提醒")

    def apply_theme(self, palette: dict[str, str], mode: str, font: QFont) -> None:
        """让悬浮卡片与当前主题保持一致。"""
        self.setFont(font)
        is_dark = mode == "dark"
        card_bg = palette["card"]
        border = palette["border"]
        text = palette["text"]
        subtext = palette["subtext"]
        primary = palette["primary"]
        pause_bg = "#E75B56" if not is_dark else "#D95C57"
        pause_hover = "#D94843" if not is_dark else "#C74A45"
        self.card.setStyleSheet(
            f"""
QFrame#miniCard {{
    background: {card_bg};
    border: 1px solid {border};
    border-radius: 18px;
}}
QLabel#miniTitle {{
    color: {text};
    font-size: 12px;
    font-weight: 700;
}}
QLabel#miniIndicator {{
    color: {primary};
    font-size: 12px;
    font-weight: 700;
}}
QLabel#miniCountdown {{
    color: {text};
    font-size: 20px;
    font-weight: 700;
}}
QLabel#miniSubtext {{
    color: {subtext};
    font-size: 11px;
}}
QPushButton#pauseButtonMini {{
    background: {pause_bg};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 0 4px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#pauseButtonMini:hover {{
    background: {pause_hover};
}}
QPushButton#statsButtonMini {{
    background: {palette["primary"]};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 0 4px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#statsButtonMini:hover {{
    background: {palette["primary_hover"]};
}}
"""
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._press_pos = event.globalPos()
            self._drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_position)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            moved_distance = (event.globalPos() - self._press_pos).manhattanLength()
            if moved_distance < 6:
                self._on_restore()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    """半屏主界面（无边框 + 置顶）。"""

    def __init__(self, config: dict) -> None:
        super().__init__()
        self._allow_close = False
        self._config = config
        self._controller = None
        self._dragging = False
        self._drag_position = QPoint()
        ui_cfg = self._config.setdefault("ui", {})
        ui_cfg.setdefault("mode", "light")
        ui_cfg.setdefault("palette", "sky_blue")
        ui_cfg.setdefault("font_scale", 100)
        ui_cfg.setdefault("pure_black", False)
        self._importance_colors = _normalize_importance_colors(ui_cfg.get("importance_colors"))
        self.setWindowTitle("今日规划")
        self._apply_window_style()
        self._apply_half_screen_geometry()
        self._build_ui()
        self.hide()

    def _apply_window_style(self) -> None:
        """设置窗口为无边框与置顶。"""
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

    def _build_ui(self) -> None:
        """搭建主界面控件。"""
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)

        layout = QVBoxLayout()
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)
        title_row = QHBoxLayout()
        title_label = QLabel("今日规划")
        self.pause_voice_button = QPushButton("🔺语音暂停")
        self.pause_voice_button.setObjectName("pauseButton")
        self.pause_voice_button.clicked.connect(self._on_toggle_voice_pause)
        hide_button = QPushButton("隐藏")
        hide_button.clicked.connect(self._on_hide_clicked)
        exit_button = QPushButton("退出程序")
        exit_button.clicked.connect(self._on_exit_clicked)
        title_row.addWidget(title_label)
        title_row.addStretch(1)
        title_row.addWidget(self.pause_voice_button)
        title_row.addWidget(hide_button)
        title_row.addWidget(exit_button)

        title_bar = QFrame()
        title_bar.setObjectName("titleBar")
        title_bar.setLayout(title_row)

        subtitle_label = QLabel("半屏主界面：可快速记录规划，也可打开固定弹窗。")
        subtitle_label.setObjectName("subtleText")

        action_row = QHBoxLayout()
        open_plan_button = QPushButton("打开日规划弹窗")
        open_plan_button.clicked.connect(self._open_plan_dialog)
        open_plan_history_button = QPushButton("查看历史规划")
        open_plan_history_button.clicked.connect(self._open_plan_history_dialog)
        open_log_button = QPushButton("打开晚间日志弹窗")
        open_log_button.clicked.connect(self._open_log_dialog)
        open_appearance_button = QPushButton("外观设置")
        open_appearance_button.clicked.connect(self._open_appearance_dialog)
        action_row.addWidget(open_plan_button)
        action_row.addWidget(open_plan_history_button)
        action_row.addWidget(open_log_button)
        action_row.addWidget(open_appearance_button)

        editor_title = QLabel("快速规划（压缩）")
        editor_title.setStyleSheet("font-size: 16px; font-weight: bold;")
        quick_row = QHBoxLayout()
        self.quick_plan_input = QLineEdit()
        self.quick_plan_input.setPlaceholderText("输入一条规划后点击添加")
        self.quick_plan_input.returnPressed.connect(self._on_add_quick_plan)
        add_quick_button = QPushButton("添加")
        add_quick_button.clicked.connect(self._on_add_quick_plan)
        self.quick_importance_combo = QComboBox()
        self.quick_importance_combo.addItems(["重要度1", "重要度2", "重要度3", "重要度4", "重要度5"])
        self.quick_importance_combo.setCurrentIndex(2)
        quick_row.addWidget(self.quick_plan_input)
        quick_row.addWidget(self.quick_importance_combo)
        quick_row.addWidget(add_quick_button)

        today_title = QLabel("今日规划（首页可编辑）")
        today_title.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.today_plan_list = QListWidget()
        self.today_plan_list.itemChanged.connect(self._on_today_item_changed)
        self.today_plan_list.setMinimumHeight(260)

        today_action_row = QHBoxLayout()
        self.selected_importance_combo = QComboBox()
        self.selected_importance_combo.addItems(["重要度1", "重要度2", "重要度3", "重要度4", "重要度5"])
        apply_importance_button = QPushButton("应用到选中项")
        apply_importance_button.clicked.connect(self._on_apply_importance_to_selected)
        remove_task_button = QPushButton("删除选中项")
        remove_task_button.clicked.connect(self._on_remove_selected_task)
        today_action_row.addWidget(self.selected_importance_combo)
        today_action_row.addWidget(apply_importance_button)
        today_action_row.addWidget(remove_task_button)
        save_today_button = QPushButton("保存今日规划")
        save_today_button.clicked.connect(self._on_save_today_plan)

        control_title = QLabel("提醒控制台")
        control_title.setStyleSheet("font-size: 16px; font-weight: bold;")

        control_row_1 = QHBoxLayout()
        self.random_enabled_checkbox = QCheckBox("启用随机提醒")
        self.random_enabled_checkbox.setChecked(bool(self._config.get("random_sound", {}).get("enabled", True)))
        control_row_1.addWidget(self.random_enabled_checkbox)
        control_row_1.addStretch(1)

        control_row_2 = QHBoxLayout()
        self.min_interval_spin = QSpinBox()
        self.min_interval_spin.setRange(1, 240)
        self.min_interval_spin.setValue(int(self._config.get("random_sound", {}).get("min_interval_minutes", 30)))
        self.max_interval_spin = QSpinBox()
        self.max_interval_spin.setRange(1, 240)
        self.max_interval_spin.setValue(int(self._config.get("random_sound", {}).get("max_interval_minutes", 60)))
        self.session_duration_spin = QSpinBox()
        self.session_duration_spin.setRange(0, 720)
        self.session_duration_spin.setValue(int(self._config.get("random_sound", {}).get("session_duration_minutes", 60)))
        control_row_2.addWidget(QLabel("最小间隔(分)"))
        control_row_2.addWidget(self.min_interval_spin)
        control_row_2.addWidget(QLabel("最大间隔(分)"))
        control_row_2.addWidget(self.max_interval_spin)
        control_row_2.addWidget(QLabel("会话时长(分)"))
        control_row_2.addWidget(self.session_duration_spin)

        control_row_3 = QHBoxLayout()
        apply_button = QPushButton("保存设置并生效")
        apply_button.clicked.connect(self._on_apply_reminder_settings)
        start_button = QPushButton("开始随机提醒")
        start_button.clicked.connect(self._on_start_random_clicked)
        stop_button = QPushButton("停止随机提醒")
        stop_button.clicked.connect(self._on_stop_random_clicked)
        control_row_3.addWidget(apply_button)
        control_row_3.addWidget(start_button)
        control_row_3.addWidget(stop_button)

        self.status_label = QLabel(self._build_status_text())
        self.status_label.setStyleSheet("color: #165DFF;")
        self.session_countdown_label = QLabel("随机会话倒计时：--:--:--")
        self.session_countdown_label.setStyleSheet("color: #165DFF;")

        quick_card = QFrame()
        quick_card.setObjectName("card")
        quick_card_layout = QVBoxLayout()
        quick_card_layout.setContentsMargins(14, 12, 14, 12)
        quick_card_layout.setSpacing(10)
        quick_card_layout.addWidget(editor_title)
        quick_card_layout.addLayout(quick_row)
        quick_card.setLayout(quick_card_layout)

        today_card = QFrame()
        today_card.setObjectName("card")
        today_card_layout = QVBoxLayout()
        today_card_layout.setContentsMargins(14, 12, 14, 12)
        today_card_layout.setSpacing(10)
        today_card_layout.addWidget(today_title)
        today_card_layout.addWidget(self.today_plan_list)
        today_card_layout.addLayout(today_action_row)
        today_card_layout.addWidget(save_today_button)
        today_card.setLayout(today_card_layout)

        reminder_card = QFrame()
        reminder_card.setObjectName("card")
        reminder_layout = QVBoxLayout()
        reminder_layout.setContentsMargins(14, 12, 14, 12)
        reminder_layout.setSpacing(10)
        reminder_layout.addWidget(control_title)
        reminder_layout.addLayout(control_row_1)
        reminder_layout.addLayout(control_row_2)
        reminder_layout.addLayout(control_row_3)
        reminder_layout.addWidget(self.session_countdown_label)
        reminder_layout.addWidget(self.status_label)
        reminder_card.setLayout(reminder_layout)

        layout.addWidget(title_bar)
        layout.addWidget(subtitle_label)
        layout.addLayout(action_row)
        layout.addWidget(quick_card)
        layout.addWidget(today_card)
        layout.addWidget(reminder_card)
        central.setLayout(layout)
        self.apply_ui_preferences(save=False)
        self._refresh_today_plan_list()

    def _apply_half_screen_geometry(self) -> None:
        """按配置设置半屏尺寸和左右位置。"""
        screen = QApplication.primaryScreen()
        if screen is None:
            self.resize(720, 800)
            return

        geometry = screen.availableGeometry()
        tray_config = self._config.get("tray", {})
        width_ratio = tray_config.get("half_screen_width_ratio", 0.5)
        position = tray_config.get("half_screen_position", "left")

        width = int(geometry.width() * width_ratio)
        height = int(geometry.height() * 0.8)
        x = geometry.left() if position == "left" else geometry.right() - width + 1
        y = geometry.top() + int(geometry.height() * 0.1)
        self.setGeometry(x, y, width, height)

    def _on_add_quick_plan(self) -> None:
        """快速添加一条任务到今日列表。"""
        content = self.quick_plan_input.text().strip()
        if not content:
            QMessageBox.information(self, "提示", "请输入规划内容后再添加。")
            return
        importance = self.quick_importance_combo.currentIndex() + 1
        self._append_today_item(content=content, importance=importance, done=False)
        self.quick_plan_input.clear()
        self._set_status("已添加今日规划，记得点击“保存今日规划”。")

    def _on_save_today_plan(self) -> None:
        """将首页今日规划列表保存到当天文件。"""
        self._sort_today_items()
        tasks = []
        for index in range(self.today_plan_list.count()):
            item = self.today_plan_list.item(index)
            payload = item.data(Qt.UserRole)
            if isinstance(payload, dict):
                tasks.append(
                    {
                        "content": str(payload.get("content", "")).strip(),
                        "importance": int(payload.get("importance", 3)),
                        "done": bool(payload.get("done", False)),
                    }
                )
        try:
            file_path = overwrite_today_plan_tasks(tasks)
        except Exception as error:
            QMessageBox.warning(self, "保存失败", f"保存今日规划失败：{error}")
            return
        QMessageBox.information(self, "保存成功", f"今日规划已保存：{file_path.name}")
        self._set_status("今日规划已保存，可继续编辑。")
        self._refresh_today_plan_list()

    def _append_today_item(self, content: str, importance: int, done: bool, sort_now: bool = True) -> None:
        item = QListWidgetItem(content)
        flags = item.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable
        item.setFlags(flags)
        item.setCheckState(Qt.Checked if done else Qt.Unchecked)
        item.setData(
            Qt.UserRole,
            {
                "content": content,
                "importance": importance,
                "done": done,
            },
        )
        self._apply_today_item_style(item)
        self.today_plan_list.addItem(item)
        if sort_now:
            self._sort_today_items()

    def _apply_today_item_style(self, item: QListWidgetItem) -> None:
        payload = item.data(Qt.UserRole) if isinstance(item.data(Qt.UserRole), dict) else {}
        importance = int(payload.get("importance", 3))
        done = bool(payload.get("done", False))
        if importance < 1:
            importance = 1
        if importance > 5:
            importance = 5
        item.setForeground(QBrush(QColor(self._importance_colors.get(importance, "#26B7A6"))))
        font = QFont()
        font.setStrikeOut(done)
        item.setFont(font)

    def _persist_ui_preferences(self) -> None:
        try:
            save_config(self._config)
        except Exception as error:
            append_runtime_log(f"保存 UI 配置失败：{error}")

    def _resolve_effective_palette(self, palette_key: str, mode: str, pure_black: bool) -> dict[str, str]:
        palette_meta = _theme_palettes().get(palette_key, _theme_palettes()["sky_blue"])
        palette = dict(palette_meta["dark" if mode == "dark" else "light"])
        if mode == "dark" and pure_black:
            palette["bg"] = "#000000"
            palette["card"] = "#111111"
            palette["input_bg"] = "#171717"
            palette["chip_bg"] = "#1B1B1B"
            palette["border"] = "#2B2B2B"
        return palette

    def apply_ui_preferences(self, save: bool = False) -> None:
        """从 config.ui 应用颜色/字体/字号。"""
        ui_cfg = self._config.setdefault("ui", {})
        palette_key = str(ui_cfg.get("palette", "sky_blue")).strip() or "sky_blue"
        if palette_key not in _theme_palettes():
            palette_key = "sky_blue"
        ui_cfg["palette"] = palette_key

        mode = str(ui_cfg.get("mode", "light")).strip() or "light"
        if mode not in {"auto", "light", "dark"}:
            mode = "light"
        ui_cfg["mode"] = mode
        resolved_mode = _resolve_theme_mode(mode)

        default_importance = _theme_palettes()[palette_key]["importance"]
        merged_importance = dict(default_importance)
        merged_importance.update(_normalize_importance_colors(ui_cfg.get("importance_colors")))
        self._importance_colors = merged_importance
        ui_cfg["importance_colors"] = {str(k): v for k, v in self._importance_colors.items()}

        family = str(ui_cfg.get("font_family", "")).strip()
        # 兼容历史配置：如果缺少 font_scale，回退按 font_size 估算。
        scale = int(ui_cfg.get("font_scale", 0))
        if scale <= 0:
            legacy_size = int(ui_cfg.get("font_size", 12))
            scale = int(round((legacy_size / 12) * 100))
        if scale < 90:
            scale = 90
        if scale > 130:
            scale = 130
        ui_cfg["font_scale"] = scale
        size = int(round(12 * scale / 100))
        ui_cfg["font_size"] = size

        font = QFont(family if family else self.font().family(), size)
        app = QApplication.instance()
        if app is not None:
            app.setFont(font)
        self.setFont(font)
        self.today_plan_list.setFont(font)
        self.quick_plan_input.setFont(font)
        self.session_countdown_label.setFont(font)
        self.status_label.setFont(font)
        effective_palette = self._resolve_effective_palette(
            palette_key=palette_key,
            mode=resolved_mode,
            pure_black=bool(ui_cfg.get("pure_black", False)),
        )
        self.setStyleSheet(
            self._build_theme_stylesheet(
                palette=effective_palette,
            )
        )
        if hasattr(self, "_controller") and self._controller is not None:
            self._controller.apply_mini_widget_theme(effective_palette, resolved_mode, font)

        for idx in range(self.today_plan_list.count()):
            self._apply_today_item_style(self.today_plan_list.item(idx))

        if save:
            self._persist_ui_preferences()

    def _build_theme_stylesheet(self, palette: dict[str, str]) -> str:
        return f"""
QWidget#root {{
    background: {palette['bg']};
    color: {palette['text']};
}}
QFrame#titleBar {{
    background: transparent;
    border: 0;
    border-bottom: 1px solid {palette['border']};
    padding-bottom: 4px;
}}
QFrame#card {{
    background: {palette['card']};
    border: 1px solid {palette['border']};
    border-radius: 16px;
}}
QLabel#subtleText {{
    color: {palette['subtext']};
}}
QPushButton {{
    background: {palette['primary']};
    color: white;
    border: none;
    border-radius: 12px;
    padding: 8px 14px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {palette['primary_hover']};
}}
QPushButton#pauseButton {{
    background: #E74C3C;
    color: white;
    border-radius: 12px;
    padding: 6px 12px;
}}
QPushButton#pauseButton:hover {{
    background: #D63E2E;
}}
QPushButton#pauseButtonMini {{
    background: #E74C3C;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 2px 4px;
}}
QPushButton#pauseButtonMini:hover {{
    background: #D63E2E;
}}
QLineEdit, QTextEdit, QListWidget, QSpinBox, QComboBox, QFontComboBox {{
    background: {palette['input_bg']};
    border: 1px solid {palette['border']};
    border-radius: 10px;
    padding: 6px;
}}
QCheckBox {{
    spacing: 8px;
}}
QListWidget::item {{
    border-radius: 8px;
    background: {palette['chip_bg']};
    margin: 3px 0;
    padding: 6px;
}}
QListWidget::item:selected {{
    background: {palette['border']};
}}
"""

    def _on_today_item_changed(self, item: QListWidgetItem) -> None:
        payload = item.data(Qt.UserRole)
        if not isinstance(payload, dict):
            payload = {"content": item.text(), "importance": 3, "done": False}
        payload["content"] = item.text().strip()
        payload["done"] = item.checkState() == Qt.Checked
        item.setData(Qt.UserRole, payload)
        self._apply_today_item_style(item)
        self._sort_today_items()

    def _on_apply_importance_to_selected(self) -> None:
        item = self.today_plan_list.currentItem()
        if item is None:
            QMessageBox.information(self, "提示", "请先选择一条规划。")
            return
        payload = item.data(Qt.UserRole)
        if not isinstance(payload, dict):
            payload = {"content": item.text().strip(), "importance": 3, "done": False}
        payload["importance"] = self.selected_importance_combo.currentIndex() + 1
        item.setData(Qt.UserRole, payload)
        self._apply_today_item_style(item)
        self._sort_today_items()
        self._set_status("已更新选中规划的重要程度。")

    def _on_remove_selected_task(self) -> None:
        row = self.today_plan_list.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择一条规划。")
            return
        self.today_plan_list.takeItem(row)
        self._set_status("已删除选中规划。")

    def _on_toggle_voice_pause(self) -> None:
        if self._controller is None:
            QMessageBox.information(self, "提示", "控制器尚未准备好，请稍后重试。")
            return
        self._controller.toggle_voice_pause()

    def set_voice_pause_ui(self, paused: bool) -> None:
        self.pause_voice_button.setText("🔺语音继续" if paused else "🔺语音暂停")

    def _today_item_sort_key(self, item: QListWidgetItem) -> tuple[int, int, str]:
        payload = item.data(Qt.UserRole) if isinstance(item.data(Qt.UserRole), dict) else {}
        done = 1 if bool(payload.get("done", False)) else 0
        importance = int(payload.get("importance", 3))
        if importance < 1:
            importance = 1
        if importance > 5:
            importance = 5
        return (done, -importance, item.text().strip().lower())

    def _sort_today_items(self) -> None:
        """自动排序：未完成优先，重要度高优先。"""
        if self.today_plan_list.count() <= 1:
            return

        current_item = self.today_plan_list.currentItem()
        self.today_plan_list.blockSignals(True)
        items: list[QListWidgetItem] = []
        while self.today_plan_list.count() > 0:
            pulled = self.today_plan_list.takeItem(0)
            if pulled is not None:
                items.append(pulled)
        items.sort(key=self._today_item_sort_key)
        for item in items:
            self.today_plan_list.addItem(item)
        if current_item is not None:
            self.today_plan_list.setCurrentItem(current_item)
        self.today_plan_list.blockSignals(False)

    def _on_apply_reminder_settings(self) -> None:
        min_interval = self.min_interval_spin.value()
        max_interval = self.max_interval_spin.value()
        if min_interval > max_interval:
            QMessageBox.warning(self, "参数错误", "最小间隔不能大于最大间隔。")
            return

        payload = {
            "random_enabled": self.random_enabled_checkbox.isChecked(),
            "min_interval": min_interval,
            "max_interval": max_interval,
            "session_duration_minutes": self.session_duration_spin.value(),
        }
        if self._controller is None:
            QMessageBox.information(self, "提示", "控制器尚未准备好，请稍后重试。")
            return
        self._controller.apply_reminder_settings(payload)

    def _on_start_random_clicked(self) -> None:
        if self._controller is None:
            QMessageBox.information(self, "提示", "控制器尚未准备好，请稍后重试。")
            return
        self._controller.start_random_reminder()

    def _on_stop_random_clicked(self) -> None:
        if self._controller is None:
            QMessageBox.information(self, "提示", "控制器尚未准备好，请稍后重试。")
            return
        self._controller.stop_random_reminder()

    def _on_exit_clicked(self) -> None:
        """主界面退出按钮。"""
        if self._controller is not None:
            self._controller.request_exit()
            return
        self.request_close()

    def _on_hide_clicked(self) -> None:
        """隐藏为悬浮小图标。"""
        if self._controller is not None:
            self._controller.request_minimize_to_mini()
            return
        self.hide()

    def _open_plan_dialog(self) -> None:
        """从主界面手动打开日规划弹窗。"""
        dialog = PlanDialog(self)
        dialog.exec_()
        self._set_status("已打开日规划弹窗。")
        self._refresh_today_plan_list()

    def _open_plan_history_dialog(self) -> None:
        dialog = PlanHistoryDialog(self)
        dialog.exec_()

    def _open_log_dialog(self) -> None:
        """从主界面手动打开晚间日志弹窗。"""
        dialog = EveningLogDialog(self)
        dialog.exec_()
        self._set_status("已打开晚间日志弹窗。")

    def _open_appearance_dialog(self) -> None:
        dialog = AppearanceSettingsDialog(self)
        dialog.exec_()
    def _refresh_today_plan_list(self) -> None:
        """刷新首页今日规划列表。"""
        today_text = _today_text()
        today_doc = load_plan_for_date(today_text)
        self.today_plan_list.blockSignals(True)
        self.today_plan_list.clear()
        if today_doc and isinstance(today_doc.get("tasks"), list):
            for task in today_doc.get("tasks", []):
                content = str(task.get("content", "")).strip()
                if not content:
                    continue
                ext = task.get("ext") if isinstance(task.get("ext"), dict) else {}
                importance = int(ext.get("importance", 3))
                done = str(task.get("status", "pending")).lower() in {"done", "completed"}
                self._append_today_item(content=content, importance=importance, done=done, sort_now=False)
        self._sort_today_items()
        self.today_plan_list.blockSignals(False)

    def _build_status_text(self) -> str:
        """生成底部状态栏文本。"""
        schedule_cfg = self._config.get("schedule", {})
        morning_time = schedule_cfg.get("morning_plan_time", "--:--")
        evening_time = schedule_cfg.get("evening_log_time", "--:--")
        return f"今日状态：早晨规划 {morning_time} | 晚间日志 {evening_time}"

    def _set_status(self, text: str) -> None:
        """更新底部状态栏。"""
        self.status_label.setText(text)

    def set_session_countdown_text(self, text: str) -> None:
        """更新随机会话倒计时文本。"""
        self.session_countdown_label.setText(f"随机会话倒计时：{text}")

    def bind_controller(self, controller) -> None:
        """绑定控制器，供界面按钮回调使用。"""
        self._controller = controller

    def mousePressEvent(self, event) -> None:  # noqa: N802
        """支持无边框窗口拖动。"""
        if event.button() == Qt.LeftButton and event.pos().y() <= 42:
            self._dragging = True
            self._drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_position)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._dragging = False
        super().mouseReleaseEvent(event)

    def toggle_visibility(self) -> None:
        """切换主界面显示/隐藏。"""
        if self.isVisible():
            self.hide()
            return

        self.show()
        self.raise_()
        self.activateWindow()

    def request_close(self) -> None:
        """允许窗口真正关闭。"""
        self._allow_close = True
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        """默认拦截关闭动作，改为隐藏，实现常驻。"""
        if self._allow_close:
            event.accept()
            return
        event.ignore()
        self.hide()


class GuiController(QObject):
    """托盘线程与 Qt 主线程之间的安全桥接器。"""

    toggle_signal = pyqtSignal()
    exit_signal = pyqtSignal()
    morning_plan_signal = pyqtSignal()
    evening_log_signal = pyqtSignal()
    alert_signal = pyqtSignal(str)
    random_session_end_signal = pyqtSignal(str)

    def __init__(self, window: MainWindow, app: QApplication, config: dict) -> None:
        super().__init__()
        self._window = window
        self._app = app
        self._config = config
        self._scheduler = None
        self._active_session_id: str | None = None
        self._tray_countdown_updater: Callable[[str], None] | None = None
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._refresh_countdown)
        self._alert_active = False
        self._mini_widget = MiniTimerWidget(
            on_restore=self._restore_main_from_mini,
            on_toggle_pause=self.toggle_voice_pause,
            on_open_stats=self._open_reminder_stats_panel,
        )
        self._window.bind_controller(self)
        ui_cfg = self._config.get("ui", {})
        palette_key = str(ui_cfg.get("palette", "sky_blue"))
        mode = _resolve_theme_mode(str(ui_cfg.get("mode", "light")))
        palette = self._window._resolve_effective_palette(
            palette_key=palette_key,
            mode=mode,
            pure_black=bool(ui_cfg.get("pure_black", False)),
        )
        self._mini_widget.apply_theme(palette, mode, self._window.font())

        self.toggle_signal.connect(self._window.toggle_visibility)
        self.exit_signal.connect(self._on_exit_requested)
        self.morning_plan_signal.connect(self._on_morning_plan_requested)
        self.evening_log_signal.connect(self._on_evening_log_requested)
        self.alert_signal.connect(self._on_alert_requested)
        self.random_session_end_signal.connect(self._on_random_session_end_requested)

    def bind_runtime(self, scheduler_bridge, countdown_updater: Callable[[str], None]) -> None:
        """绑定运行时对象（scheduler + tray 倒计时更新）。"""
        self._scheduler = scheduler_bridge
        self._tray_countdown_updater = countdown_updater
        if not self._countdown_timer.isActive():
            self._countdown_timer.start()
        self._sync_pause_ui()

    def apply_mini_widget_theme(self, palette: dict[str, str], mode: str, font: QFont) -> None:
        self._mini_widget.apply_theme(palette, mode, font)

    def request_toggle(self) -> None:
        """供托盘线程调用：请求切换界面。"""
        self.toggle_signal.emit()

    def request_exit(self) -> None:
        """供托盘线程调用：请求退出程序。"""
        self.exit_signal.emit()

    def request_minimize_to_mini(self) -> None:
        """将主界面缩小为可拖动悬浮小图标。"""
        if self._window.isVisible():
            self._window.hide()
        self._mini_widget.show()
        self._mini_widget.raise_()
        self._mini_widget.activateWindow()

    def request_open_morning_plan(self) -> None:
        self.morning_plan_signal.emit()

    def request_open_evening_log(self) -> None:
        self.evening_log_signal.emit()

    def request_alert(self, source: str) -> None:
        self.alert_signal.emit(source)

    def request_random_session_end(self, reason: str) -> None:
        """供调度线程通知：随机会话自动结束。"""
        self.random_session_end_signal.emit(reason)

    def toggle_voice_pause(self) -> None:
        """暂停/继续语音提醒（随机提醒流）。"""
        if self._scheduler is None:
            QMessageBox.information(self._window, "提示", "调度器尚未初始化。")
            return

        if self._scheduler.is_random_sound_paused():
            self._scheduler.resume_random_sound()
            self._config.setdefault("random_sound", {})["paused"] = False
            self._window._set_status("语音提醒已继续。")
            append_runtime_log("用户点击继续语音提醒。")
        else:
            self._scheduler.pause_random_sound()
            self._config.setdefault("random_sound", {})["paused"] = True
            self._window._set_status("语音提醒已暂停。")
            append_runtime_log("用户点击暂停语音提醒。")
        self._sync_pause_ui()

    def _sync_pause_ui(self) -> None:
        paused = False
        if self._scheduler is not None:
            paused = self._scheduler.is_random_sound_paused()
        self._window.set_voice_pause_ui(paused)
        self._mini_widget.set_pause_state(paused)

    def _on_morning_plan_requested(self) -> None:
        dialog = PlanDialog(self._window)
        dialog.exec_()

    def _on_evening_log_requested(self) -> None:
        dialog = EveningLogDialog(self._window)
        dialog.exec_()

    def _on_alert_requested(self, source: str) -> None:
        if self._alert_active:
            return

        self._alert_active = True
        alert_cfg = self._config.get("alert", {})
        sound_path = alert_cfg.get("sound_path") or self._config.get("random_sound", {}).get(
            "sound_path",
            "assets/alert.mp3",
        )

        source_text = "随机提醒" if source == "random_sound" else "定时提醒"
        try:
            # 用户要求：提醒只响一声，不弹确认框。
            play_once(sound_path)
            self._window._set_status(f"{source_text}已触发：提示音播放一次。")
        finally:
            self._alert_active = False

    def _on_random_session_end_requested(self, reason: str) -> None:
        """处理随机会话自动结束事件。"""
        self._finish_active_random_session(reason or "auto_end")
        self._config.setdefault("random_sound", {})["enabled"] = False
        self._config.setdefault("random_sound", {})["paused"] = False
        self._window.random_enabled_checkbox.setChecked(False)
        self.random_enabled_state_hint(False)
        self._sync_pause_ui()
        append_runtime_log("随机会话已自动结束。")

    def _refresh_countdown(self) -> None:
        if self._scheduler is None or self._tray_countdown_updater is None:
            return

        try:
            if self._scheduler.is_random_sound_paused():
                self._window.set_session_countdown_text("已暂停")
                self._mini_widget.update_countdown("已暂停")
                self._tray_countdown_updater("")
                self._sync_pause_ui()
                return

            session_remaining = self._scheduler.get_random_session_remaining_seconds()
            if session_remaining is None:
                session_text = "无限制"
            elif session_remaining <= 0:
                session_text = "00:00:00"
            else:
                hours, rem = divmod(session_remaining, 3600)
                minutes, seconds = divmod(rem, 60)
                session_text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            self._window.set_session_countdown_text(session_text)
            self._mini_widget.update_countdown(session_text)

            next_fire = self._scheduler.get_next_fire_datetime()
            if next_fire is None:
                self._tray_countdown_updater("")
                return

            threshold = int(self._config.get("tray", {}).get("countdown_threshold_minutes", 10))
            remaining = int((next_fire - datetime.now()).total_seconds())
            if remaining < 0 or remaining > threshold * 60:
                self._tray_countdown_updater("")
                return

            minutes, seconds = divmod(remaining, 60)
            self._tray_countdown_updater(f"{minutes:02d}:{seconds:02d}")
        except Exception:
            # 倒计时计算异常时自动隐藏，避免影响主流程。
            self._tray_countdown_updater("")

    def _on_exit_requested(self) -> None:
        """在 Qt 主线程中安全退出。"""
        self._finish_active_random_session("interrupted")
        self._countdown_timer.stop()
        self._mini_widget.hide()
        self._window.request_close()
        self._app.quit()

    def apply_reminder_settings(self, payload: dict) -> None:
        """从 GUI 控制台应用提醒设置，并热更新到运行时。"""
        random_enabled = bool(payload["random_enabled"])
        min_interval = int(payload["min_interval"])
        max_interval = int(payload["max_interval"])
        session_duration_minutes = int(payload["session_duration_minutes"])

        if min_interval > max_interval:
            QMessageBox.warning(self._window, "参数错误", "最小间隔不能大于最大间隔。")
            return

        random_cfg = self._config.setdefault("random_sound", {})
        random_cfg["enabled"] = random_enabled
        random_cfg["min_interval_minutes"] = min_interval
        random_cfg["max_interval_minutes"] = max_interval
        random_cfg["session_duration_minutes"] = session_duration_minutes
        if not random_enabled:
            random_cfg["paused"] = False
            self._finish_active_random_session("manual_stop")

        try:
            config_path = save_config(self._config)
        except Exception as error:
            QMessageBox.warning(self._window, "保存失败", f"提醒设置保存失败：{error}")
            return

        if self._scheduler is not None:
            self._scheduler.reload_config(self._config)
        self._sync_pause_ui()

        self._window._set_status(
            f"设置已生效：随机提醒={'开' if random_enabled else '关'}，间隔 {min_interval}-{max_interval} 分钟，会话 {session_duration_minutes} 分钟。"
        )
        append_runtime_log(f"提醒设置已更新并写回：{config_path}")
        QMessageBox.information(self._window, "设置已生效", "提醒设置已保存并即时生效。")

    def start_random_reminder(self) -> None:
        """手动启动随机提醒。"""
        if self._scheduler is None:
            QMessageBox.information(self._window, "提示", "调度器尚未初始化。")
            return

        if self._active_session_id and self._scheduler.is_random_sound_running():
            self.random_enabled_state_hint(True)
            return

        self._scheduler.start_random_sound()
        self._config.setdefault("random_sound", {})["enabled"] = True
        self._config.setdefault("random_sound", {})["paused"] = False
        self._window.random_enabled_checkbox.setChecked(True)
        target_minutes = int(self._config.get("random_sound", {}).get("session_duration_minutes", 0) or 0)
        try:
            session_id, _ = start_random_session(target_minutes=target_minutes, start_time=datetime.now())
            self._active_session_id = session_id
        except Exception as error:
            append_runtime_log(f"开始会话记录失败：{error}")
        self.random_enabled_state_hint(True)
        self._sync_pause_ui()
        append_runtime_log("用户手动开启随机提醒。")

    def stop_random_reminder(self) -> None:
        """手动停止随机提醒。"""
        if self._scheduler is None:
            QMessageBox.information(self._window, "提示", "调度器尚未初始化。")
            return

        self._scheduler.stop_random_sound()
        self._finish_active_random_session("manual_stop")
        self._config.setdefault("random_sound", {})["enabled"] = False
        self._config.setdefault("random_sound", {})["paused"] = False
        self._window.random_enabled_checkbox.setChecked(False)
        self.random_enabled_state_hint(False)
        self._sync_pause_ui()
        append_runtime_log("用户手动停止随机提醒。")

    def random_enabled_state_hint(self, enabled: bool) -> None:
        text = "随机提醒已开启。等待下一次触发。" if enabled else "随机提醒已停止。"
        self._window._set_status(text)

    def _restore_main_from_mini(self) -> None:
        """点击悬浮小图标后恢复主界面。"""
        self._mini_widget.hide()
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()

    def _open_reminder_stats_panel(self) -> None:
        """从悬浮小组件打开会话统计轻量面板。"""
        dialog = SessionStatsPanelDialog(self._window)
        dialog.exec_()

    def _finish_active_random_session(self, reason: str) -> None:
        """结束当前活跃会话并落盘；没有活跃会话则忽略。"""
        if not self._active_session_id:
            return
        try:
            end_random_session(
                session_id=self._active_session_id,
                end_reason=reason,
                end_time=datetime.now(),
            )
        except Exception as error:
            append_runtime_log(f"结束会话记录失败：{error}")
        finally:
            self._active_session_id = None
