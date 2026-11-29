"""命令行入口。"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from . import __version__, launchd, runner, schedule
from .store import Job, Store, StoreError


def _store(args) -> Store:
    return Store(Path(args.home) if getattr(args, "home", "") else None)


def cmd_add(args) -> int:
    store = _store(args)
    schedule.parse_cron(args.schedule)  # 先校验
    job = Job(name=args.name, schedule=args.schedule, command=args.command, cwd=args.cwd or "")
    store.add(job)
    print("加好了：%s（%s）" % (job.name, schedule.describe(job.schedule)))
    if args.install:
        print("plist：%s" % launchd.install(job, store))
    return 0


def cmd_list(args) -> int:
    store = _store(args)
    jobs = store.load()
    if args.json:
        print(json.dumps([job.to_dict() for job in jobs], ensure_ascii=False, indent=2))
        return 0
    if not jobs:
        print("还没有任务，用 croncat add 加一个")
        return 0
    for job in jobs:
        mark = "on " if job.enabled else "off"
        print("%s %-16s %-18s %s" % (mark, job.name, schedule.describe(job.schedule), job.command))
    return 0


def cmd_rm(args) -> int:
    store = _store(args)
    job = store.get(args.name)
    if job.enabled:
        launchd.uninstall(job, store, Path(args.plist_dir) if args.plist_dir else None)
    store.remove(args.name)
    print("删掉了：%s" % args.name)
    return 0


def cmd_toggle(args) -> int:
    store = _store(args)
    job = store.set_enabled(args.name, args.enable)
    print("%s → %s" % (job.name, "启用" if job.enabled else "停用"))
    if job.enabled:
        launchd.install(job, store, Path(args.plist_dir) if args.plist_dir else None)
    else:
        launchd.uninstall(job, store, Path(args.plist_dir) if args.plist_dir else None)
    return 0


def cmd_run(args) -> int:
    store = _store(args)
    job = store.get(args.name)
    code = runner.run_job(job, store)
    print("跑完了，退出码 %d，日志：%s" % (code, store.log_path(job.name)))
    return 0 if code == 0 else 1


def cmd_logs(args) -> int:
    store = _store(args)
    job = store.get(args.name)
    print(runner.tail(store.log_path(job.name), args.lines))
    return 0


def cmd_install(args) -> int:
    store = _store(args)
    job = store.get(args.name)
    path = launchd.install(job, store, Path(args.plist_dir) if args.plist_dir else None)
    print("已托管：%s" % path)
    return 0


def cmd_uninstall(args) -> int:
    store = _store(args)
    job = store.get(args.name)
    launchd.uninstall(job, store, Path(args.plist_dir) if args.plist_dir else None)
    print("已卸载：%s" % args.name)
    return 0


CRON_LINE = re.compile(r"^\s*([^#][^\s]*\s+[^\s]+\s+[^\s]+\s+[^\s]+\s+[^\s]+)\s+(.+)$")


def cmd_import(args) -> int:
    store = _store(args)
    try:
        raw = subprocess.run(["crontab", "-l"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except OSError as exc:
        raise StoreError("读取 crontab 失败：%s" % exc)
    if raw.returncode != 0:
        raise StoreError("本机没有 crontab（或为空）")
    added = 0
    for line in raw.stdout.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        match = CRON_LINE.match(line)
        if not match:
            continue
        spec, command = match.group(1), match.group(2)
        try:
            schedule.parse_cron(spec)
        except schedule.ScheduleError:
            continue
        name = "cron-%02d" % (added + 1)
        if args.dry_run:
            print("[dry-run] %s  %s  %s" % (name, spec, command))
        else:
            try:
                store.add(Job(name=name, schedule=spec, command=command))
            except StoreError as exc:
                print("跳过 %s：%s" % (name, exc))
                continue
            print("导入 %s  %s  %s" % (name, spec, command))
        added += 1
    print("共 %d 条" % added)
    return 0


def cmd_export(args) -> int:
    store = _store(args)
    for job in store.load():
        if job.enabled:
            print("%s  %s" % (job.schedule, job.command))
    return 0


def cmd_status(args) -> int:
    store = _store(args)
    jobs = store.load()
    print("home: %s" % store.home)
    print("任务: %d 个（启用 %d）" % (len(jobs), sum(1 for job in jobs if job.enabled)))
    for job in jobs:
        log = store.log_path(job.name)
        size = log.stat().st_size if log.exists() else 0
        print("  %-16s %-6s 日志 %d 字节" % (job.name, "on" if job.enabled else "off", size))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="croncat", description="本地定时任务管家")
    parser.add_argument("--version", action="version", version="croncat %s" % __version__)
    parser.add_argument("--home", default="", help="数据目录（默认 ~/.croncat 或 $CRONCAT_HOME）")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add", help="添加任务")
    p.add_argument("name")
    p.add_argument("schedule", help='cron 五段或 "@every 15m"')
    p.add_argument("command", help="要执行的 shell 命令")
    p.add_argument("--cwd", default="")
    p.add_argument("--install", action="store_true", help="顺手交给 launchd")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="列出任务")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("rm", help="删除任务")
    p.add_argument("name")
    p.add_argument("--plist-dir", default="")
    p.set_defaults(func=cmd_rm)

    p = sub.add_parser("enable", help="启用并托管")
    p.add_argument("name")
    p.add_argument("--plist-dir", default="")
    p.set_defaults(func=cmd_toggle, enable=True)

    p = sub.add_parser("disable", help="停用并卸载")
    p.add_argument("name")
    p.add_argument("--plist-dir", default="")
    p.set_defaults(func=cmd_toggle, enable=False)

    p = sub.add_parser("run", help="立刻跑一次")
    p.add_argument("name")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("logs", help="看日志")
    p.add_argument("name")
    p.add_argument("-n", "--lines", type=int, default=40)
    p.set_defaults(func=cmd_logs)

    p = sub.add_parser("install", help="写 plist 并交给 launchd")
    p.add_argument("name")
    p.add_argument("--plist-dir", default="")
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("uninstall", help="从 launchd 卸载")
    p.add_argument("name")
    p.add_argument("--plist-dir", default="")
    p.set_defaults(func=cmd_uninstall)

    p = sub.add_parser("import-crontab", help="把 crontab 里的任务导进来")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("export-crontab", help="导出成 crontab 行")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("status", help="概览")
    p.set_defaults(func=cmd_status)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (StoreError, schedule.ScheduleError, launchd.LaunchdError) as exc:
        print("croncat: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
