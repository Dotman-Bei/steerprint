"""ISO-8601 UTC helpers. Stored timestamps are always YYYY-MM-DDTHH:MM:SSZ."""

from __future__ import annotations

from datetime import UTC, datetime


def parse_ts(s: str) -> float:
    """ISO-8601 string ('...Z', '+00:00' or another offset) to epoch seconds. Naive means UTC."""
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.timestamp()


def fmt_ts(x: float) -> str:
    return datetime.fromtimestamp(x, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm_ts(s: str | None) -> str | None:
    """Normalise any ISO-8601 string to UTC 'Z' form, so string order equals time order."""
    return None if s is None else fmt_ts(parse_ts(s))


def now_iso() -> str:
    return fmt_ts(datetime.now(tz=UTC).timestamp())
