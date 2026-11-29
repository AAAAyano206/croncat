# Changelog

## v0.1.0 — 2026-11-29

第一个版本。

- 任务 CRUD + JSON 存储（`~/.croncat/jobs.json`）
- 五段 cron / `@daily` 等别名 / `@every 15m` 三种时间写法
- 生成 launchd plist（StartCalendarInterval / StartInterval）并 `launchctl bootstrap`
- `run` 立刻执行 + 日志追加，`logs` 查看，`status` 概览
- `import-crontab` / `export-crontab` 与现有 crontab 互通
