"""A daily source is aged in weekdays: its publisher prints nothing at a weekend.

Counted in calendar days, a Thursday print read on a Monday morning was four days old, so every daily card on
the funding desk read "aging" each Monday until the publishers opened. On Monday 30 Nov 2026, after the
Thanksgiving holiday, 29 of 37 cards did, while no publisher had anything newer.
"""
import pandas as pd
import pytest

from seiche.engines import money_market as mm


def status(observed: str, evaluated: str, cadence: str = "daily") -> str:
    age = mm._freshness_age(pd.Timestamp(observed), pd.Timestamp(evaluated), cadence)
    return mm._freshness_status(age, cadence)


@pytest.mark.parametrize("observed,evaluated,weekdays", [
    ("2026-11-25", "2026-11-30", 3),   # Wed to Mon across Thanksgiving: Thu, Fri, Mon
    ("2026-11-19", "2026-11-23", 2),   # Thu to Mon: Fri, Mon
    ("2026-11-20", "2026-11-23", 1),   # Fri to Mon
    ("2026-11-20", "2026-11-22", 0),   # Fri to Sun: no weekday has passed
    ("2026-11-16", "2026-11-19", 3),   # Mon to Thu
    ("2026-11-16", "2026-11-23", 5),   # Mon to the next Mon
    ("2026-11-16", "2026-11-24", 6),
    ("2026-11-23", "2026-11-23", 0),
    ("2026-11-24", "2026-11-23", 0),   # an observation dated after the evaluation is not negative
])
def test_weekdays_since_counts_monday_to_friday_after_the_observation(observed, evaluated, weekdays):
    assert mm._weekdays_since(pd.Timestamp(observed), pd.Timestamp(evaluated)) == weekdays


def test_a_weekend_or_a_holiday_does_not_age_a_daily_print():
    assert status("2026-11-19", "2026-11-23") == "fresh"   # every ordinary Monday morning
    assert status("2026-11-25", "2026-11-30") == "fresh"   # the Monday after Thanksgiving
    assert status("2026-11-20", "2026-11-22") == "fresh"


def test_midweek_the_rule_is_the_one_it_replaced():
    # Calendar rule: fresh through 3 days, aging through 7. With no weekend in between the two agree day for day.
    assert [status("2026-11-16", day) for day in ("2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20")] == [
        "fresh", "fresh", "fresh", "aging"]
    # And a print that stops arriving turns stale on the same day as before: Monday's, on the Tuesday after.
    assert status("2026-11-16", "2026-11-23") == "aging"
    assert status("2026-11-16", "2026-11-24") == "stale"
    assert status("2026-11-20", "2026-11-27") == "aging"
    assert status("2026-11-20", "2026-11-30") == "stale"


def test_weekly_and_monthly_sources_keep_their_calendar_ages():
    assert mm._freshness_age(pd.Timestamp("2026-11-13"), pd.Timestamp("2026-11-23"), "weekly") == 10
    assert status("2026-11-13", "2026-11-23", "weekly") == "fresh"
    assert status("2026-11-12", "2026-11-23", "weekly") == "aging"
    assert status("2026-11-01", "2026-11-23", "weekly") == "stale"
    assert status("2026-10-09", "2026-11-23", "monthly") == "fresh"
    assert status("2026-09-30", "2026-11-23", "monthly") == "aging"
    assert status("2026-08-31", "2026-11-23", "monthly") == "stale"
    # A cadence the table does not name keeps the general calendar thresholds.
    assert status("2026-11-16", "2026-11-23", "quarterly") == "fresh"


def test_the_thresholds_say_what_they_are_counted_in():
    assert mm._FRESHNESS_THRESHOLDS == {"daily": (3, 5), "weekly": (10, 21), "monthly": (45, 75)}
