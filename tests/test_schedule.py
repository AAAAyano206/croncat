import pytest

from croncat import schedule


def test_parse_cron_fields():
    parsed = schedule.parse_cron("*/5 9-18 * * 1-5")
    assert parsed["minute"] == "*/5"
    assert parsed["weekday"] == "1-5"


def test_aliases_and_every():
    assert schedule.parse_cron("@daily")["hour"] == "0"
    assert schedule.parse_cron("@every 15m") == {"every": 900}


@pytest.mark.parametrize("bad", ["* * *", "* * * * * *", "99 * * * *", "@every 0m", "@nope"])
def test_bad_schedules(bad):
    with pytest.raises(schedule.ScheduleError):
        schedule.parse_cron(bad)


def test_describe():
    assert schedule.describe("*/10 * * * *") == "每 10 分钟"
    assert schedule.describe("0 8 * * *") == "每天 08:00"
    assert schedule.describe("@every 2h") == "每 2 小时"
