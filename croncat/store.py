"""任务定义与本地存储。"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


class StoreError(RuntimeError):
    pass


def default_home() -> Path:
    return Path(os.environ.get("CRONCAT_HOME") or (Path.home() / ".croncat"))


@dataclass
class Job:
    name: str
    schedule: str
    command: str
    cwd: str = ""
    env: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "schedule": self.schedule,
            "command": self.command,
            "cwd": self.cwd,
            "env": self.env,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Job":
        return cls(
            name=data["name"],
            schedule=data["schedule"],
            command=data["command"],
            cwd=data.get("cwd", ""),
            env=dict(data.get("env") or {}),
            enabled=bool(data.get("enabled", True)),
        )


class Store:
    def __init__(self, home: Optional[Path] = None):
        self.home = Path(home) if home else default_home()
        self.path = self.home / "jobs.json"
        self.logs = self.home / "logs"
        self.plists = self.home / "plists"

    def ensure(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        self.logs.mkdir(parents=True, exist_ok=True)
        self.plists.mkdir(parents=True, exist_ok=True)

    def load(self) -> List[Job]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise StoreError("jobs.json 坏了：%s" % exc)
        return [Job.from_dict(item) for item in data.get("jobs", [])]

    def save(self, jobs: List[Job]) -> None:
        self.ensure()
        payload = json.dumps({"version": 1, "jobs": [job.to_dict() for job in jobs]}, ensure_ascii=False, indent=2)
        fd, tmp = tempfile.mkstemp(dir=str(self.home), prefix=".jobs-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def add(self, job: Job) -> None:
        jobs = self.load()
        if any(existing.name == job.name for existing in jobs):
            raise StoreError("已经有一个叫 %s 的任务了" % job.name)
        jobs.append(job)
        self.save(jobs)

    def get(self, name: str) -> Job:
        for job in self.load():
            if job.name == name:
                return job
        raise StoreError("没有这个任务：%s" % name)

    def remove(self, name: str) -> None:
        jobs = [job for job in self.load() if job.name != name]
        if len(jobs) == len(self.load()):
            raise StoreError("没有这个任务：%s" % name)
        self.save(jobs)

    def set_enabled(self, name: str, enabled: bool) -> Job:
        jobs = self.load()
        for job in jobs:
            if job.name == name:
                job.enabled = enabled
                self.save(jobs)
                return job
        raise StoreError("没有这个任务：%s" % name)

    def log_path(self, name: str) -> Path:
        return self.logs / ("%s.log" % name)
