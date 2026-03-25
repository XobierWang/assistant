# My AI Project（桌面端 V1.0）

## 运行

在项目根目录执行：

```bash
python main.py
```

### 若启动后立刻闪退 / 无界面（Windows 常见）

部分环境（例如 **Anaconda 自带的 `python`**）与当前 PyQt5 组合时，可能在创建 `QApplication` 时**原生崩溃**。请改用 **官方 CPython 3.11–3.13**，安装依赖后再运行，例如：

```bash
python -m pip install -r requirements.txt
python main.py
```

本机若已安装独立解释器，也可显式指定路径运行（示例）：

```bash
D:\python3.13\python.exe -m pip install -r requirements.txt
D:\python3.13\python.exe main.py
```

## 配置

编辑根目录 `config.yaml`：托盘、早晚定时、随机提示音、提醒音路径等。

## 说明

- 首次启动会显示主界面；可最小化/隐藏后通过托盘常驻。
- 托盘倒计时通过图标标题/提示展示（受系统能力限制，可能与 PRD「图标正下方」有差异）。
