"""生成 launchd plist，并调用 launchctl 托管。"""

from __future__ import annotations

import os
import plistlib
import subprocess
from pathlib import Path
from typing import List, Optional

from .schedule import parse_cron
from .store import Job

LABEL_PREFIX = "local.croncat."

FIELD_KEYS = {
    "minute": "Minute",
    "hour": "Hour",
    "day": "Day",
    "month": "Month",
    "weekday": "Weekday",
}


class LaunchdError(RuntimeError):
    pass


def label(job: Job) -> str:
    return LABEL_PREFIX + job.name


def _numeric_values(spec: str) -> Optional[List[int]]:
    """cron 字段 → StartCalendarInterval 能接受的整数列表；太复杂返回 None。"""

    if spec == "*":
        return None
    values: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if "/" in part:
            base, step = part.split("/", 1)
            step = int(step)
            if base == "*":
                continue
            return None
        if "-" in part:
            start, end = (int(x) for x in part.split("-", 1))
            values.extend(range(start, end + 1))
        else:
            values.append(int(part))
    return values or None


def calendar_intervals(job: Job) -> List[dict]:
    parsed = parse_cron(job.schedule)
    if "every" in parsed:
        return []
    # 取能表达的最小组合：分钟 × 小时（都展开），其余字段无法展开就整段设为通配
    minutes = _numeric_values(parsed["minute"])
    hours = _numeric_values(parsed["hour"])
    base = {}
    for name in ("day", "month", "weekday"):
        values = _numeric_values(parsed[name])
        if values:
            base[FIELD_KEYS[name]] = values[0]
    if minutes is None and hours is None:
        return [dict(base)]
    if minutes is None:
        minutes = [0]
    if hours is None:
        hours = list(range(24))
    return [dict(base, Minute=minute, Hour=hour) for hour in hours for minute in minutes]


def plist_payload(job: Job, store) -> bytes:
    parsed = parse_cron(job.schedule)
    payload = {
        "Label": label(job),
        "ProgramArguments": ["/bin/sh", "-lc", job.command],
        "StandardOutPath": str(store.log_path(job.name)),
        "StandardErrorPath": str(store.log_path(job.name)),
        "RunAtLoad": False,
    }
    if job.cwd:
        payload["WorkingDirectory"] = job.cwd
    if job.env:
        payload["EnvironmentVariables"] = job.env
    if "every" in parsed:
        payload["StartInterval"] = int(parsed["every"])
    else:
        payload["StartCalendarInterval"] = calendar_intervals(job)
    return plistlib.dumps(payload)


def plist_path(job: Job, store, plist_dir: Optional[Path] = None) -> Path:
    directory = Path(plist_dir) if plist_dir else store.plists
    directory.mkdir(parents=True, exist_ok=True)
    return directory / ("%s.plist" % label(job))


def write_plist(job: Job, store, plist_dir: Optional[Path] = None) -> Path:
    path = plist_path(job, store, plist_dir)
    path.write_bytes(plist_payload(job, store))
    return path


def launchctl_binary() -> str:
    return os.environ.get("CRONCAT_LAUNCHCTL") or "launchctl"


def _launchctl(*args: str) -> str:
    if os.environ.get("CRONCAT_NO_LAUNCHCTL"):
        return ""
    try:
        proc = subprocess.run(
            [launchctl_binary(), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
    except OSError as exc:
        raise LaunchdError("launchctl 不可用：%s" % exc)
    if proc.returncode != 0:
        message = (proc.stderr or proc.stdout).strip().splitlines()
        raise LaunchdError("launchctl %s 失败：%s" % (" ".join(args), message[-1] if message else "?"))
    return proc.stdout


def install(job: Job, store, plist_dir: Optional[Path] = None) -> Path:
    path = write_plist(job, store, plist_dir)
    domain = "gui/%d" % os.getuid()
    _launchctl("bootout", domain, str(path))
    _launchctl("bootstrap", domain, str(path))
    return path


def uninstall(job: Job, store, plist_dir: Optional[Path] = None) -> None:
    path = plist_path(job, store, plist_dir)
    domain = "gui/%d" % os.getuid()
    if path.exists():
        _launchctl("bootout", domain, str(path))
        path.unlink()
