"""cron 表达式与 @every 的解析。"""

from __future__ import annotations

import re
from typing import Dict


class ScheduleError(ValueError):
    pass


EVERY = re.compile(r"^@every\s+(\d+)\s*([smhd])$", re.IGNORECASE)
UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}

FIELDS = ("minute", "hour", "day", "month", "weekday")
RANGES = {"minute": (0, 59), "hour": (0, 23), "day": (1, 31), "month": (1, 12), "weekday": (0, 6)}

ALIASES = {
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@weekly": "0 0 * * 0",
    "@monthly": "0 0 1 * *",
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
}


def parse_every(spec: str):
    match = EVERY.match(spec.strip())
    if not match:
        raise ScheduleError("不认识的 @every 写法：%s（例子：@every 15m）" % spec)
    amount = int(match.group(1))
    unit = match.group(2).lower()
    if amount <= 0:
        raise ScheduleError("@every 的间隔必须大于 0")
    return {"every": amount * UNIT_SECONDS[unit]}


def _check_field(name: str, value: str) -> None:
    low, high = RANGES[name]
    for part in value.split(","):
        part = part.strip()
        if part == "*":
            continue
        step = 1
        if "/" in part:
            part, raw_step = part.split("/", 1)
            step = int(raw_step)
            if step <= 0:
                raise ScheduleError("%s 的步长必须大于 0" % name)
        if part == "*":
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            start, end = int(start), int(end)
        else:
            start = end = int(part)
        if not (low <= start <= high and low <= end <= high and start <= end):
            raise ScheduleError("%s 超出范围 %d–%d：%s" % (name, low, high, part))


def parse_cron(spec: str) -> Dict[str, str]:
    """把五段 cron 拆成 dict；只支持 * , - / 这几种写法。"""

    text = spec.strip()
    if text.startswith("@"):
        if text.lower().startswith("@every"):
            return parse_every(text)
        alias = ALIASES.get(text.lower())
        if not alias:
            raise ScheduleError("不认识的别名：%s" % text)
        text = alias
    parts = text.split()
    if len(parts) != 5:
        raise ScheduleError("cron 需要 5 段：分 时 日 月 周（收到 %d 段）" % len(parts))
    for name, value in zip(FIELDS, parts):
        _check_field(name, value)
    return dict(zip(FIELDS, parts))


def describe(spec: str) -> str:
    try:
        parsed = parse_cron(spec)
    except ScheduleError:
        return "无效"
    if "every" in parsed:
        seconds = parsed["every"]
        for unit, base in (("天", 86400), ("小时", 3600), ("分钟", 60), ("秒", 1)):
            if seconds % base == 0:
                return "每 %d %s" % (seconds // base, unit)
        return "每 %d 秒" % seconds
    if parsed["minute"].startswith("*/") and parsed["hour"] == "*":
        return "每 %s 分钟" % parsed["minute"][2:]
    if parsed["hour"] != "*" and parsed["minute"].isdigit() and parsed["day"] == "*" and parsed["month"] == "*":
        return "每天 %02d:%02d" % (int(parsed["hour"]), int(parsed["minute"]))
    return spec
