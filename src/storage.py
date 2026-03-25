"""负责读取本地配置文件的模块。"""

import json  # 用来把 Python 字典保存成 JSON 文件。
import shutil  # 用来备份旧文件，避免覆盖后丢数据。
from datetime import date, datetime  # 用来拿到日期和当前时间。
from pathlib import Path  # 用 Path 处理文件路径，跨系统更稳。

import yaml  # 用 PyYAML 解析 config.yaml。


def load_config() -> dict:
    """读取项目根目录的 config.yaml，并返回 Python 字典。"""
    # __file__ 是当前这个文件（storage.py）的路径。
    # resolve() 把它变成绝对路径，方便后续稳定定位。
    current_file = Path(__file__).resolve()

    # 当前文件在 src/ 目录里，所以父级的父级就是项目根目录。
    project_root = current_file.parent.parent

    # 把项目根目录和 config.yaml 拼起来，得到配置文件完整路径。
    config_path = project_root / "config.yaml"

    # 用 UTF-8 打开配置文件并读取内容。
    with config_path.open("r", encoding="utf-8") as file:
        # safe_load 会把 YAML 文本解析成 Python 对象（通常是字典）。
        config = yaml.safe_load(file)

    # 如果文件是空的，safe_load 会返回 None；这里兜底成空字典。
    if config is None:
        return {}

    # 正常情况下，直接把解析好的配置字典返回给调用方。
    return config


def _get_project_root() -> Path:
    """拿到项目根目录路径。"""
    # storage.py 在 src/ 目录里，所以往上两级就是项目根目录。
    return Path(__file__).resolve().parent.parent


def _ensure_data_directories() -> tuple[Path, Path, Path]:
    """确保 data/daily_plan、data/daily_log、data/backup 目录都存在。"""
    # 定位到项目根目录下的 data 文件夹。
    data_dir = _get_project_root() / "data"

    # 定位日规划目录。
    daily_plan_dir = data_dir / "daily_plan"

    # 定位日志目录。
    daily_log_dir = data_dir / "daily_log"

    # 定位备份目录。
    backup_dir = data_dir / "backup"

    # 如果目录不存在，就自动创建；parents=True 会连上级一起建好。
    daily_plan_dir.mkdir(parents=True, exist_ok=True)
    daily_log_dir.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)

    # 返回目录路径，给保存函数直接使用。
    return daily_plan_dir, daily_log_dir, backup_dir


def _read_json_file(file_path: Path) -> dict | None:
    """读取 JSON 文件；文件不存在或内容异常时返回 None。"""
    if not file_path.exists():
        return None

    try:
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError):
        return None

    if isinstance(data, dict):
        return data
    return None


def _backup_existing_file(file_path: Path, backup_dir: Path) -> None:
    """在覆盖前备份旧文件，避免用户数据丢失。"""
    if not file_path.exists():
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file_path = backup_dir / f"{file_path.stem}_{timestamp}.json"
    shutil.copy2(file_path, backup_file_path)


def _normalize_plan_document(data: dict) -> dict:
    """把传入的数据整理成 PRD 里的日规划结构。"""
    today_text = date.today().isoformat()
    now_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 如果已经是标准结构，直接补齐必要字段后返回。
    if isinstance(data.get("tasks"), list):
        normalized = dict(data)
        normalized.setdefault("date", today_text)
        normalized.setdefault("create_time", now_text)
        normalized["update_time"] = now_text
        normalized.setdefault("create_device", "desktop")
        normalized.setdefault("ext", {})
        return normalized

    # 兼容早期简单格式：{"task": "...", "status": "..."}
    task_text = str(data.get("task", "")).strip()
    task_status = str(data.get("status", "pending")).strip() or "pending"
    return {
        "date": today_text,
        "create_time": now_text,
        "update_time": now_text,
        "create_device": "desktop",
        "tasks": [
            {
                "task_id": f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "time": "",
                "content": task_text,
                "need_remind": False,
                "status": task_status,
                "ext": {},
            }
        ],
        "ext": {},
    }


def _merge_plan_document(existing_data: dict | None, new_data: dict) -> dict:
    """把新规划追加到当天文件里，而不是覆盖旧任务。"""
    normalized_new = _normalize_plan_document(new_data)
    if existing_data is None:
        return normalized_new

    normalized_existing = _normalize_plan_document(existing_data)
    merged = dict(normalized_existing)
    merged_tasks = list(normalized_existing.get("tasks", []))
    merged_tasks.extend(normalized_new.get("tasks", []))
    merged["tasks"] = merged_tasks
    merged["update_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return merged


def save_plan(data: dict) -> Path:
    """把日规划数据保存到 data/daily_plan/YYYY-MM-DD.json。"""
    # 先确保 data 相关目录都已经存在，防止写文件时报错。
    daily_plan_dir, _, backup_dir = _ensure_data_directories()

    # 生成“今天日期”的文件名，例如 2026-03-25.json。
    today_filename = f"{date.today().isoformat()}.json"

    # 拼出最终文件路径。
    plan_file_path = daily_plan_dir / today_filename

    # 先读取当天已有内容；如果存在，就把新任务追加进去。
    existing_data = _read_json_file(plan_file_path)
    merged_data = _merge_plan_document(existing_data, data)

    # 真正覆盖写入前，先把旧文件备份一份，避免用户数据丢失。
    _backup_existing_file(plan_file_path, backup_dir)

    # 把整理后的完整数据写入 JSON 文件，ensure_ascii=False 保证中文正常保存。
    with plan_file_path.open("w", encoding="utf-8") as file:
        json.dump(merged_data, file, ensure_ascii=False, indent=2)

    # 把保存后的文件路径返回，方便上层需要时做后续处理。
    return plan_file_path


def save_log(data: dict) -> Path:
    """把日志数据保存到 data/daily_log/YYYY-MM-DD.json。"""
    # 先确保 data 相关目录都已经存在，防止写文件时报错。
    _, daily_log_dir, backup_dir = _ensure_data_directories()

    # 使用今天日期作为日志文件名。
    today_filename = f"{date.today().isoformat()}.json"

    # 拼出最终文件路径。
    log_file_path = daily_log_dir / today_filename

    # 覆盖前先备份旧日志，避免同一天多次保存时把上一版直接冲掉。
    _backup_existing_file(log_file_path, backup_dir)

    # 把传入的数据写入 JSON 文件。
    with log_file_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    # 返回日志文件路径，便于后续扩展时使用。
    return log_file_path


def append_runtime_log(message: str) -> Path:
    """把运行时异常或提示追加写入 data/daily_log/runtime_YYYY-MM-DD.log。"""
    _, daily_log_dir, _ = _ensure_data_directories()
    log_file_path = daily_log_dir / f"runtime_{date.today().isoformat()}.log"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with log_file_path.open("a", encoding="utf-8") as file:
        file.write(f"[{timestamp}] {message}\n")

    return log_file_path


def save_config(config: dict) -> Path:
    """把最新配置写回 config.yaml（写回前自动备份旧配置）。"""
    project_root = _get_project_root()
    config_path = project_root / "config.yaml"
    _, _, backup_dir = _ensure_data_directories()

    # 写回前先备份，避免配置被误改后无法恢复。
    if config_path.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file_path = backup_dir / f"config_{timestamp}.yaml"
        shutil.copy2(config_path, backup_file_path)

    with config_path.open("w", encoding="utf-8") as file:
        yaml.safe_dump(config, file, allow_unicode=True, sort_keys=False)

    return config_path


def load_plan_for_date(target_date: str) -> dict | None:
    """读取指定日期的日规划文件。"""
    daily_plan_dir, _, _ = _ensure_data_directories()
    file_path = daily_plan_dir / f"{target_date}.json"
    return _read_json_file(file_path)


def list_recent_plan_dates(limit: int = 14) -> list[str]:
    """列出最近的日规划日期（新到旧）。"""
    daily_plan_dir, _, _ = _ensure_data_directories()
    files = sorted(daily_plan_dir.glob("*.json"), key=lambda p: p.name, reverse=True)
    return [p.stem for p in files[:limit]]


def overwrite_today_plan_from_lines(lines: list[str]) -> Path:
    """用多行文本覆盖今天的规划任务（写入前自动备份）。"""
    clean_lines = [line.strip() for line in lines if line.strip()]
    today_text = date.today().isoformat()
    now_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    tasks = []
    for idx, content in enumerate(clean_lines, start=1):
        tasks.append(
            {
                "task_id": f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{idx}",
                "time": "",
                "content": content,
                "need_remind": False,
                "status": "pending",
                "ext": {},
            }
        )

    document = {
        "date": today_text,
        "create_time": now_text,
        "update_time": now_text,
        "create_device": "desktop",
        "tasks": tasks,
        "ext": {},
    }

    daily_plan_dir, _, backup_dir = _ensure_data_directories()
    file_path = daily_plan_dir / f"{today_text}.json"
    _backup_existing_file(file_path, backup_dir)
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(document, file, ensure_ascii=False, indent=2)
    return file_path


def overwrite_today_plan_tasks(tasks: list[dict]) -> Path:
    """用结构化任务覆盖今天的规划（写入前自动备份）。"""
    today_text = date.today().isoformat()
    now_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    normalized_tasks: list[dict] = []
    for idx, task in enumerate(tasks, start=1):
        content = str(task.get("content", "")).strip()
        if not content:
            continue

        importance = int(task.get("importance", 3))
        if importance < 1:
            importance = 1
        if importance > 5:
            importance = 5

        is_done = bool(task.get("done", False))
        status = "done" if is_done else "pending"
        normalized_tasks.append(
            {
                "task_id": f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{idx}",
                "time": "",
                "content": content,
                "need_remind": False,
                "status": status,
                "ext": {"importance": importance},
            }
        )

    document = {
        "date": today_text,
        "create_time": now_text,
        "update_time": now_text,
        "create_device": "desktop",
        "tasks": normalized_tasks,
        "ext": {},
    }

    daily_plan_dir, _, backup_dir = _ensure_data_directories()
    file_path = daily_plan_dir / f"{today_text}.json"
    _backup_existing_file(file_path, backup_dir)
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(document, file, ensure_ascii=False, indent=2)
    return file_path


def load_log_for_date(target_date: str) -> dict | None:
    """读取指定日期的晚间日志文件。"""
    _, daily_log_dir, _ = _ensure_data_directories()
    file_path = daily_log_dir / f"{target_date}.json"
    return _read_json_file(file_path)


def list_recent_log_dates(limit: int = 14) -> list[str]:
    """列出最近的晚间日志日期（新到旧）。"""
    _, daily_log_dir, _ = _ensure_data_directories()
    files = sorted(daily_log_dir.glob("*.json"), key=lambda p: p.name, reverse=True)
    return [p.stem for p in files[:limit]]
