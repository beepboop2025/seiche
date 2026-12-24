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


# A source that truly stopped publishing is a real gap and must still show as one. The weekday rule removes only
# the weekend non-event; it never lets an old print pass for a current one.
@pytest.mark.parametrize("observed,evaluated,expected", [
    ("2026-11-16", "2026-11-26", "stale"),   # Mon print read 8 weekdays later (Thu of the next week)
    ("2026-11-25", "2026-12-07", "stale"),   # the Wed 25 Nov print, if nothing newer had come by Mon 7 Dec
    ("2026-11-02", "2026-11-30", "stale"),   # four weeks without a print
])
def test_a_daily_source_that_stopped_still_reads_stale(observed, evaluated, expected):
    assert status(observed, evaluated) == expected


def _served_desk(weekdays_after_last_print: int) -> tuple[dict, pd.Timestamp, pd.Timestamp]:
    from test_money_market import _world

    built = mm.analyze(**_world())
    last_print = pd.Timestamp(next(
        metric for section in built["sections"] for metric in section["metrics"] if metric["id"] == "policy.sofr"
    )["asof"])
    evaluated = last_print + pd.offsets.BDay(weekdays_after_last_print)
    return mm.refresh_for_evaluation(built, evaluation_asof=evaluated), last_print, evaluated


def test_a_served_desk_shows_a_stopped_daily_source_as_stale_with_its_calendar_age():
    from test_money_market import _card

    served, last_print, evaluated = _served_desk(8)
    calendar_age = int((evaluated - last_print).days)
    assert calendar_age > 8   # the printed age counts the weekends too
    sofr = _card(served, "policy.sofr")
    assert sofr["freshness"] == "stale"
    assert sofr["age_days_vs_evaluation_asof"] == calendar_age
    source = next(row for row in served["source_metadata"] if row["id"] == "fred_sofr")
    assert source["freshness"] == "stale"
    assert source["age_days_vs_evaluation_asof"] == calendar_age


def test_a_served_desk_read_after_a_weekend_keeps_a_current_daily_print_fresh():
    from test_money_market import _card

    served, last_print, evaluated = _served_desk(3)
    assert evaluated.day_of_week < 5
    sofr = _card(served, "policy.sofr")
    assert sofr["freshness"] == "fresh"
    assert sofr["age_days_vs_evaluation_asof"] == int((evaluated - last_print).days)


def test_the_served_freshness_block_states_the_weekday_rule_it_applied():
    served, _, _ = _served_desk(3)
    freshness = served["freshness"]
    assert "a daily source is aged in weekdays" in freshness["basis"]
    assert freshness["thresholds_days"]["daily"] == {"fresh_through": 3, "aging_through": 5, "counted_in": "weekdays"}
    assert freshness["thresholds_days"]["weekly"]["counted_in"] == "calendar_days"


def test_a_snapshot_built_before_the_weekday_rule_is_served_with_it():
    from test_money_market import _world

    built = mm.analyze(**_world())
    built["freshness"]["basis"] = "age of each source's latest used observation; cadence-specific thresholds"
    built["freshness"]["thresholds_days"] = {"daily": {"fresh_through": 3, "aging_through": 7}}
    served = mm.refresh_for_evaluation(built, evaluation_asof=pd.Timestamp(built["freshness"]["desk_asof"]))
    assert served["freshness"]["basis"] == mm._FRESHNESS_BASIS
    assert served["freshness"]["thresholds_days"]["daily"]["counted_in"] == "weekdays"
