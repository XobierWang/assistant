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
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.sound import play_once
from src.storage import (
    append_runtime_log,
    list_recent_log_dates,
    list_recent_plan_dates,
    load_log_for_date,
    load_plan_for_date,
    overwrite_today_plan_tasks,
    save_config,
    save_log,
    save_plan,
)


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_text() -> str:
    return datetime.now().strftime("%Y-%m-%d")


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


def _theme_presets() -> dict[str, dict]:
    """主题预设：一键切换整套颜色 + 字号。"""
    return {
        "high_contrast": {
            "name": "高对比",
            "font_size": 14,
            "importance_colors": {
                1: "#99E2D0",
                2: "#4FD6B8",
                3: "#1EC0A2",
                4: "#0B9A8C",
                5: "#005F66",
            },
        },
        "eye_care": {
            "name": "护眼",
            "font_size": 13,
            "importance_colors": {
                1: "#A7E3D3",
                2: "#7DD8C4",
                3: "#4FC9B4",
                4: "#2BAF9E",
                5: "#1D8B84",
            },
        },
        "dark": {
            "name": "深色",
            "font_size": 13,
            "importance_colors": {
                1: "#7BB7C2",
                2: "#4A9FB0",
                3: "#2D859A",
                4: "#1E647B",
                5: "#0F4257",
            },
        },
    }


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
    """外观设置弹窗：颜色、字体、字号、主题预设。"""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self._window = window
        self.setWindowTitle("外观设置")
        self.setModal(True)
        self.resize(760, 420)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout()
        layout.addWidget(QLabel("主题预设（整套颜色 + 字号）"))

        preset_row = QHBoxLayout()
        high_contrast_btn = QPushButton("高对比")
        high_contrast_btn.clicked.connect(lambda: self._apply_theme("high_contrast"))
        eye_care_btn = QPushButton("护眼")
        eye_care_btn.clicked.connect(lambda: self._apply_theme("eye_care"))
        dark_btn = QPushButton("深色")
        dark_btn.clicked.connect(lambda: self._apply_theme("dark"))
        preset_row.addWidget(high_contrast_btn)
        preset_row.addWidget(eye_care_btn)
        preset_row.addWidget(dark_btn)
        layout.addLayout(preset_row)

        layout.addWidget(QLabel("重要度颜色"))
        color_row = QHBoxLayout()
        self.color_level_combo = QComboBox()
        self.color_level_combo.addItems(["重要度1", "重要度2", "重要度3", "重要度4", "重要度5"])
        choose_color_button = QPushButton("修改该级颜色")
        choose_color_button.clicked.connect(self._on_choose_importance_color)
        reset_colors_button = QPushButton("恢复默认配色")
        reset_colors_button.clicked.connect(self._on_reset_importance_colors)
        color_row.addWidget(self.color_level_combo)
        color_row.addWidget(choose_color_button)
        color_row.addWidget(reset_colors_button)
        layout.addLayout(color_row)

        layout.addWidget(QLabel("字体与字号"))
        font_row = QHBoxLayout()
        self.font_family_combo = QFontComboBox()
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(10, 30)
        ui_cfg = self._window._config.get("ui", {})
        self.font_size_spin.setValue(int(ui_cfg.get("font_size", 12)))
        family = str(ui_cfg.get("font_family", "")).strip()
        if family:
            self.font_family_combo.setCurrentFont(QFont(family))
        apply_font_button = QPushButton("应用字体与字号")
        apply_font_button.clicked.connect(self._on_apply_font_settings)
        font_row.addWidget(self.font_family_combo)
        font_row.addWidget(self.font_size_spin)
        font_row.addWidget(apply_font_button)
        layout.addLayout(font_row)

        self.setLayout(layout)

    def _apply_theme(self, theme_key: str) -> None:
        presets = _theme_presets()
        preset = presets.get(theme_key)
        if preset is None:
            return
        ui_cfg = self._window._config.setdefault("ui", {})
        ui_cfg["font_size"] = int(preset["font_size"])
        ui_cfg["importance_colors"] = {str(k): v for k, v in preset["importance_colors"].items()}
        self.font_size_spin.setValue(int(preset["font_size"]))
        self._window.apply_ui_preferences(save=True)
        self._window._set_status(f"已应用主题：{preset['name']}")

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
        ui_cfg["importance_colors"] = {str(k): v for k, v in _default_importance_colors().items()}
        self._window.apply_ui_preferences(save=True)
        self._window._set_status("已恢复默认重要度配色。")

    def _on_apply_font_settings(self) -> None:
        ui_cfg = self._window._config.setdefault("ui", {})
        ui_cfg["font_size"] = self.font_size_spin.value()
        ui_cfg["font_family"] = self.font_family_combo.currentFont().family()
        self._window.apply_ui_preferences(save=True)
        self._window._set_status("字体与字号已应用。")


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


class MiniTimerWidget(QWidget):
    """隐藏主界面后的悬浮小图标（可拖动、可恢复主界面）。"""

    def __init__(self, on_restore: Callable[[], None]) -> None:
        super().__init__()
        self._on_restore = on_restore
        self._dragging = False
        self._drag_position = QPoint()
        self._press_pos = QPoint()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setFixedSize(160, 56)
        self.setStyleSheet("background-color: #165DFF; border-radius: 10px; color: white;")

        layout = QVBoxLayout()
        layout.setContentsMargins(8, 6, 8, 6)
        title = QLabel("提醒状态")
        title.setStyleSheet("font-size: 12px; font-weight: bold; color: white;")
        self.countdown_label = QLabel("--:--:--")
        self.countdown_label.setStyleSheet("font-size: 14px; color: white;")
        layout.addWidget(title)
        layout.addWidget(self.countdown_label)
        self.setLayout(layout)

    def update_countdown(self, text: str) -> None:
        self.countdown_label.setText(text)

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
        self.setCentralWidget(central)

        layout = QVBoxLayout()
        title_row = QHBoxLayout()
        title_label = QLabel("今日规划")
        title_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        hide_button = QPushButton("隐藏")
        hide_button.clicked.connect(self._on_hide_clicked)
        exit_button = QPushButton("退出程序")
        exit_button.clicked.connect(self._on_exit_clicked)
        title_row.addWidget(title_label)
        title_row.addStretch(1)
        title_row.addWidget(hide_button)
        title_row.addWidget(exit_button)

        title_bar = QFrame()
        title_bar.setLayout(title_row)
        title_bar.setStyleSheet("QFrame { border-bottom: 1px solid #D9D9D9; padding-bottom: 4px; }")

        subtitle_label = QLabel("半屏主界面：可快速记录规划，也可打开固定弹窗。")
        subtitle_label.setStyleSheet("color: #4E5969;")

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

        layout.addWidget(title_bar)
        layout.addWidget(subtitle_label)
        layout.addLayout(action_row)
        layout.addWidget(editor_title)
        layout.addLayout(quick_row)
        layout.addWidget(today_title)
        layout.addWidget(self.today_plan_list)
        layout.addLayout(today_action_row)
        layout.addWidget(save_today_button)
        layout.addWidget(control_title)
        layout.addLayout(control_row_1)
        layout.addLayout(control_row_2)
        layout.addLayout(control_row_3)
        layout.addWidget(self.session_countdown_label)
        layout.addWidget(self.status_label)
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

    def apply_ui_preferences(self, save: bool = False) -> None:
        """从 config.ui 应用颜色/字体/字号。"""
        ui_cfg = self._config.setdefault("ui", {})
        self._importance_colors = _normalize_importance_colors(ui_cfg.get("importance_colors"))
        ui_cfg["importance_colors"] = {str(k): v for k, v in self._importance_colors.items()}

        family = str(ui_cfg.get("font_family", "")).strip()
        size = int(ui_cfg.get("font_size", 12))
        if size < 10:
            size = 10
        if size > 30:
            size = 30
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

        for idx in range(self.today_plan_list.count()):
            self._apply_today_item_style(self.today_plan_list.item(idx))

        if save:
            self._persist_ui_preferences()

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

    def __init__(self, window: MainWindow, app: QApplication, config: dict) -> None:
        super().__init__()
        self._window = window
        self._app = app
        self._config = config
        self._scheduler = None
        self._tray_countdown_updater: Callable[[str], None] | None = None
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._refresh_countdown)
        self._alert_active = False
        self._mini_widget = MiniTimerWidget(on_restore=self._restore_main_from_mini)
        self._window.bind_controller(self)

        self.toggle_signal.connect(self._window.toggle_visibility)
        self.exit_signal.connect(self._on_exit_requested)
        self.morning_plan_signal.connect(self._on_morning_plan_requested)
        self.evening_log_signal.connect(self._on_evening_log_requested)
        self.alert_signal.connect(self._on_alert_requested)

    def bind_runtime(self, scheduler_bridge, countdown_updater: Callable[[str], None]) -> None:
        """绑定运行时对象（scheduler + tray 倒计时更新）。"""
        self._scheduler = scheduler_bridge
        self._tray_countdown_updater = countdown_updater
        if not self._countdown_timer.isActive():
            self._countdown_timer.start()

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

    def _refresh_countdown(self) -> None:
        if self._scheduler is None or self._tray_countdown_updater is None:
            return

        try:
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

        try:
            config_path = save_config(self._config)
        except Exception as error:
            QMessageBox.warning(self._window, "保存失败", f"提醒设置保存失败：{error}")
            return

        if self._scheduler is not None:
            self._scheduler.reload_config(self._config)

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

        self._scheduler.start_random_sound()
        self._config.setdefault("random_sound", {})["enabled"] = True
        self._window.random_enabled_checkbox.setChecked(True)
        self.random_enabled_state_hint(True)
        append_runtime_log("用户手动开启随机提醒。")

    def stop_random_reminder(self) -> None:
        """手动停止随机提醒。"""
        if self._scheduler is None:
            QMessageBox.information(self._window, "提示", "调度器尚未初始化。")
            return

        self._scheduler.stop_random_sound()
        self._config.setdefault("random_sound", {})["enabled"] = False
        self._window.random_enabled_checkbox.setChecked(False)
        self.random_enabled_state_hint(False)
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
