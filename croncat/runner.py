"""立刻跑一次任务、写日志。"""

from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from .store import Job, Store


def run_job(job: Job, store: Store, timeout: int = 0) -> int:
    store.ensure()
    path = store.log_path(job.name)
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n===== %s · %s =====\n" % (stamp, job.command))
        fh.flush()
        try:
            proc = subprocess.run(
                ["/bin/sh", "-lc", job.command],
                cwd=job.cwd or None,
                env={**__import__("os").environ, **job.env},
                stdout=fh,
                stderr=subprocess.STDOUT,
                timeout=timeout if timeout > 0 else None,
            )
            code = proc.returncode
        except subprocess.TimeoutExpired:
            fh.write("\n[超时] %d 秒\n" % timeout)
            code = 124
        fh.write("\n===== 退出码 %d =====\n" % code)
    return code


def tail(path: Path, lines: int = 40) -> str:
    if not path.exists():
        return ""
    content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(content[-lines:])
