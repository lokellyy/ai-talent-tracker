from datetime import date, datetime, timezone

import pytest

from tracker.notes import parse_date

TODAY = date(2026, 12, 2)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("2026-11-20T10:00:00+00:00", date(2026, 11, 20)),
        ("2026-11-20", date(2026, 11, 20)),
        ("Nov 20, 2026", date(2026, 11, 20)),
        ("Fri, 20 Nov 2026 08:00:00 GMT", date(2026, 11, 20)),
        ("2024-05", date(2024, 5, 1)),
        (datetime(2025, 1, 2, 3, 4, tzinfo=timezone.utc), date(2025, 1, 2)),
        (date(2025, 1, 2), date(2025, 1, 2)),
        (1732000000, date(2024, 11, 19)),
    ],
)
def test_parses_real_dates(raw, expected):
    assert parse_date(raw, today=TODAY) == expected


@pytest.mark.parametrize("raw", [None, "", "Opinion15", "15", "yesterday", "not a date", 10**20])
def test_junk_falls_back_to_today(raw):
    assert parse_date(raw, today=TODAY) == TODAY


def test_default_fallback_is_real_today():
    assert parse_date("Opinion15") == date.today()
