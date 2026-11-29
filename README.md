# croncat

本地定时任务管家：一条命令记住任务，交给 launchd 托管，日志随时翻。

[![test](https://github.com/AAAAyano206/croncat/actions/workflows/test.yml/badge.svg)](https://github.com/AAAAyano206/croncat/actions/workflows/test.yml)
[![release](https://github.com/AAAAyano206/croncat/actions/workflows/release.yml/badge.svg)](https://github.com/AAAAyano206/croncat/actions/workflows/release.yml)

macOS 上大家一般把定时任务塞进 launchd 或 crontab，时间一长就散成十几个 plist / 一行行没注释的 crontab。croncat 把它们收编：

- 任务定义存在一个 JSON 里，可读可 diff
- `install` 生成标准 launchd plist 并 `launchctl bootstrap`
- `run` 立刻跑一次，输出追加进日志
- `import-crontab` 把现有 crontab 导进来，`export-crontab` 也能导回去

## 安装

```bash
pipx install git+https://github.com/AAAAyano206/croncat
```

## 快速开始

```bash
croncat add backup "30 3 * * *" "~/work/scripts/backup.sh"
croncat add heartbeat "@every 15m" "date >> ~/hb.log"
croncat list
croncat run backup          # 先手动跑一次，确认脚本没问题
croncat install backup      # 交给 launchd
croncat logs backup -n 50   # 看最近日志
```

停用 / 修改：

```bash
croncat disable backup
croncat rm backup --plist-dir ~/Library/LaunchAgents
```

## 支持的时间写法

| 写法 | 含义 |
| --- | --- |
| `分 时 日 月 周` | 标准五段 cron，支持 `*`、数字、`a-b`、`a,b`、`*/n` |
| `@hourly` `@daily` `@weekly` `@monthly` `@yearly` | crontab 别名 |
| `@every 15m` / `@every 2h` / `@every 30s` | 固定间隔（launchd 的 StartInterval） |

五段 cron 会展开成 `StartCalendarInterval`；`@every` 用 `StartInterval`。

## 命令

| 命令 | 作用 |
| --- | --- |
| `add NAME SCHEDULE COMMAND [--cwd DIR] [--install]` | 加任务并校验时间写法 |
| `list [--json]` | 列出任务 |
| `run NAME` | 立刻跑一次，写日志 |
| `logs NAME [-n N]` | 看日志尾巴 |
| `install NAME` / `uninstall NAME` | 写/删 plist 并 `launchctl bootstrap` / `bootout` |
| `enable NAME` / `disable NAME` | 启停 + 托管/卸载 |
| `rm NAME` | 删除任务（先卸载） |
| `import-crontab [--dry-run]` | 把 `crontab -l` 导进来 |
| `export-crontab` | 导出成 crontab 行 |
| `status` | 概览 |

`--home` 或 `CRONCAT_HOME` 可以换数据目录；`--plist-dir` 可以指定 plist 输出位置（默认 `~/.croncat/plists`，安装时可用 `~/Library/LaunchAgents`）。

## 数据与隐私

- 任务：`~/.croncat/jobs.json`
- 日志：`~/.croncat/logs/<name>.log`
- plist：`~/.croncat/plists/<label>.plist`
- 只调用本机 `launchctl` / `crontab`，不联网、不上传。

## 开发

```bash
uv venv .venv && uv pip install -e ".[dev]"
.venv/bin/python -m pytest
```

测试里用 `CRONCAT_LAUNCHCTL=/bin/true` 和 monkeypatch 避免真的碰 launchd。

## 发版

```bash
git tag -a v0.2.0 -m "v0.2.0" && git push origin main v0.2.0
```

## License

MIT © 2026 ayano
