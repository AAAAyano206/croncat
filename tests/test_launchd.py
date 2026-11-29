import plistlib

from croncat import launchd
from croncat.store import Job


def test_plist_calendar(store, tmp_path):
    job = Job(name="backup", schedule="30 3 * * *", command="echo hi")
    path = launchd.write_plist(job, store, tmp_path)
    data = plistlib.loads(path.read_bytes())
    assert data["Label"] == "local.croncat.backup"
    assert data["StartCalendarInterval"] == [{"Minute": 30, "Hour": 3}]
    assert data["ProgramArguments"][-1] == "echo hi"


def test_plist_interval_and_env(store, tmp_path):
    job = Job(name="beat", schedule="@every 5m", command="date", env={"A": "1"})
    data = plistlib.loads(launchd.plist_payload(job, store))
    assert data["StartInterval"] == 300
    assert data["EnvironmentVariables"] == {"A": "1"}


def test_launchctl_called(store, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setenv("CRONCAT_LAUNCHCTL", "/bin/true")
    monkeypatch.setattr(launchd, "_launchctl", lambda *args: calls.append(args))
    job = Job(name="x", schedule="0 * * * *", command="true")
    path = launchd.install(job, store, tmp_path)
    assert path.exists()
    assert calls and calls[-1][0] == "bootstrap"
