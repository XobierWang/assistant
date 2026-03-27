import os
import sys

from PyQt5.QtCore import QLibraryInfo
from PyQt5.QtWidgets import QApplication

from src.gui import GuiController, MainWindow
from src.scheduler import SchedulerBridge
from src.storage import append_runtime_log, load_config  # 从存储模块导入“读取配置”函数。
from src.tray import TrayApp


def _prepare_qt_runtime() -> None:
    """显式注入 Qt 插件路径，避免 Windows 上 qpa 插件找不到。"""
    plugins_path = QLibraryInfo.location(QLibraryInfo.PluginsPath)
    if plugins_path and os.path.isdir(plugins_path):
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = plugins_path
        existing = os.environ.get("QT_PLUGIN_PATH", "").strip()
        os.environ["QT_PLUGIN_PATH"] = f"{plugins_path};{existing}" if existing else plugins_path
        append_runtime_log(f"Qt 插件路径已设置：{plugins_path}")
    else:
        append_runtime_log(f"Qt 插件路径无效：{plugins_path}")


def main():
    # 程序启动后先加载配置，确保各模块都能拿到最新参数。
    config = load_config()
    log_path = append_runtime_log("程序启动：main() 已进入。")
    print(f"启动日志已写入：{log_path}")
    _prepare_qt_runtime()

    # 创建 Qt 应用与主界面（先隐藏，等托盘点击后再显示）。
    app = QApplication(sys.argv)
    # 托盘型程序常驻后台，不因主窗口被隐藏而自动退出。
    app.setQuitOnLastWindowClosed(False)
    window = MainWindow(config)
    controller = GuiController(window, app, config)

    # 用非阻塞模式启动托盘，与 Qt 主循环共存。
    tray_app = TrayApp(
        config=config,
        on_toggle=controller.request_toggle,
        on_exit=controller.request_exit,
    )
    tray_ready = True
    try:
        tray_app.run_detached()
    except Exception as error:
        tray_ready = False
        append_runtime_log(f"托盘初始化失败：{error}")
        print(f"温馨提示：托盘初始化失败，已回退为直接显示主界面。错误：{error}")

    scheduler_bridge = SchedulerBridge(
        config=config,
        on_morning_plan=controller.request_open_morning_plan,
        on_evening_log=controller.request_open_evening_log,
        on_alert=controller.request_alert,
        on_random_session_end=controller.request_random_session_end,
    )
    scheduler_bridge.start()
    controller.bind_runtime(scheduler_bridge=scheduler_bridge, countdown_updater=tray_app.update_countdown)
    # 无论托盘是否成功，首次启动都先显示一次主界面，避免“程序在跑但看不见”。
    window.show()
    window.raise_()
    window.activateWindow()
    if tray_ready:
        append_runtime_log("托盘初始化成功，主界面已显示（可手动隐藏后使用托盘常驻）。")
    else:
        append_runtime_log("托盘初始化失败，已回退为主界面模式。")

    # 当 Qt 应用退出时，主动通知托盘结束循环。
    app.aboutToQuit.connect(tray_app.stop)
    app.aboutToQuit.connect(scheduler_bridge.stop)

    # 进入 Qt 主事件循环，程序常驻运行。
    app.exec_()


if __name__ == "__main__":
    main()
