import json

from croncat import cli


def run(capsys, *args):
    code = cli.main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


def test_add_list_run_logs(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CRONCAT_HOME", str(tmp_path / "home"))
    assert run(capsys, "add", "hello", "* * * * *", "echo 你好", "--json" if False else "--cwd", str(tmp_path))[0] == 0
    code, out, _ = run(capsys, "list", "--json")
    assert code == 0 and json.loads(out)[0]["name"] == "hello"
    code, out, _ = run(capsys, "run", "hello")
    assert code == 0 and "退出码 0" in out
    code, out, _ = run(capsys, "logs", "hello")
    assert "你好" in out


def test_bad_schedule_and_unknown(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CRONCAT_HOME", str(tmp_path / "home"))
    assert run(capsys, "add", "x", "not a cron", "true")[0] == 2
    assert run(capsys, "run", "missing")[0] == 2


def test_import_dry_run(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CRONCAT_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(
        cli.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "0 5 * * * /bin/true\n"})()
    )
    code, out, _ = run(capsys, "import-crontab", "--dry-run")
    assert code == 0 and "0 5 * * *" in out
