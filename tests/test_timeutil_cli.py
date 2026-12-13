from steerprint import cli
from steerprint.timeutil import fmt_ts, norm_ts, parse_ts


def test_round_trip():
    assert parse_ts("1970-01-01T00:01:00Z") == 60.0
    assert fmt_ts(60.0) == "1970-01-01T00:01:00Z"


def test_norm_ts_converts_offsets_to_utc():
    assert norm_ts("2026-12-05T12:08:28+01:00") == "2026-12-05T11:08:28Z"
    assert norm_ts("2026-12-05T11:08:28Z") == "2026-12-05T11:08:28Z"


def test_norm_ts_none():
    assert norm_ts(None) is None


def test_help_lists_commands(capsys):
    assert cli.main(["--help"]) == 0
    assert "usage: steerprint <command>" in capsys.readouterr().out


def test_unknown_command(capsys):
    assert cli.main(["no-such-command"]) == 2
    assert "unknown command: no-such-command" in capsys.readouterr().err
