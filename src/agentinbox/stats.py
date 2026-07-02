"""Time-window and activity-bucketing helpers for the dashboard stats endpoint.

Kept dependency-free and pure so the bucketing logic is easy to unit-test in
isolation from the database.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

# Supported windows -> (lookback duration, bucket width).
_WINDOWS: dict[str, tuple[timedelta, timedelta]] = {
    "24h": (timedelta(hours=24), timedelta(minutes=10)),
    "7d": (timedelta(days=7), timedelta(hours=1)),
}


def window_bounds(window: str, now: datetime | None = None) -> tuple[datetime, timedelta]:
    """Return ``(start, bucket_width)`` for a named window.

    :param window: ``"24h"`` (10-minute buckets) or ``"7d"`` (hourly buckets).
    :param now: reference "current" time; defaults to :func:`datetime.now` (UTC).
    :raises ValueError: for an unknown window.
    """
    if window not in _WINDOWS:
        raise ValueError(f"Unknown window {window!r}; expected one of {sorted(_WINDOWS)}.")
    now = now or datetime.now(UTC)
    lookback, bucket_width = _WINDOWS[window]
    return now - lookback, bucket_width


def _as_utc(dt: datetime) -> datetime:
    """Coerce a possibly-naive datetime to timezone-aware UTC."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def bucket_activity(
    window: str,
    sent_times: list[datetime],
    received_times: list[datetime],
    now: datetime | None = None,
) -> list[dict]:
    """Group sent/received event timestamps into fixed-width time buckets.

    Returns a dense, chronologically-ordered list covering the whole window
    (empty buckets included as zeros) so charts have a continuous x-axis:

        ``[{"bucket": <iso>, "sent": n, "received": n}, ...]``

    Timestamps outside the window are ignored. Naive datetimes are treated as
    UTC. ``bucket`` is the ISO-8601 start of each interval.
    """
    now = now or datetime.now(UTC)
    start, bucket_width = window_bounds(window, now)
    bucket_seconds = bucket_width.total_seconds()

    total_span = (now - start).total_seconds()
    bucket_count = int(total_span // bucket_seconds) + 1

    buckets: list[dict] = [
        {
            "bucket": (start + timedelta(seconds=bucket_seconds * i)).isoformat(),
            "sent": 0,
            "received": 0,
        }
        for i in range(bucket_count)
    ]

    def _assign(times: list[datetime], key: str) -> None:
        for raw in times:
            ts = _as_utc(raw)
            if ts < start or ts > now:
                continue
            index = int((ts - start).total_seconds() // bucket_seconds)
            if 0 <= index < bucket_count:
                buckets[index][key] += 1

    _assign(sent_times, "sent")
    _assign(received_times, "received")
    return buckets
