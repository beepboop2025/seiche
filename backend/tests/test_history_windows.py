"""Own-history statistics carry the window they actually rest on.

``robust_z_1y`` and ``percentile_3y`` keep their names, but a market whose
history began six weeks ago must not read as a one-year or three-year
statistic. These tests pin the labels, the insufficient-history state and the
prose that repeats them.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from seiche import history_windows, public_rights
from seiche.domain.observation import SemanticRole
from seiche.engines import money_market
from seiche.markets.atlas import build_global_money_market_atlas
from seiche.markets.registry import default_registry
from test_global_money_market_atlas import _row

START = datetime(2026, 10, 1, tzinfo=UTC)


def _daily(days: int, *, step: int = 1) -> list[datetime]:
    return [START + timedelta(days=index) for index in range(0, days, step)]


@pytest.mark.parametrize(("days", "label"), [
    (0, "0-day"), (13, "13-day"), (14, "2-week"), (42, "6-week"), (90, "12-week"),
    (91, "2-month"), (548, "18-month"), (1100, "36-month"),
])
def test_span_label_rounds_down(days, label):
    assert history_windows.span_label(days) == label


def test_six_weeks_of_history_is_labelled_six_weeks_not_one_or_three_years():
    times = _daily(43)
    for years in (1, 3):
        window = history_windows.describe(times, years, minimum_observations=20)
        assert window["coverage"] == history_windows.PARTIAL
        assert window["label"] == "6-week"
        assert window["nominal"] == f"{years}-year"
        assert window["observations"] == 43 and window["observed_days"] == 42
        assert window["observed_from"] == START.isoformat()
        assert window["from"] < window["observed_from"]
        assert history_windows.usable(window)
    assert "6-week history (the 3-year window is not yet filled)" in history_windows.phrase(
        history_windows.describe(times, 3, minimum_observations=20)
    )


@pytest.mark.parametrize(("times", "reason"), [
    (_daily(19), "too few observations"),
    (_daily(57, step=3), "enough span, too few observations"),
    ([START + timedelta(hours=index) for index in range(40)], "enough observations, too short a span"),
    ([], "no history"),
])
def test_below_the_minimum_is_insufficient_history(times, reason):
    window = history_windows.describe(times, 1, minimum_observations=20)
    assert window["coverage"] == history_windows.INSUFFICIENT, reason
    assert window["label"] == "insufficient history"
    assert not history_windows.usable(window)


def test_history_that_reaches_the_nominal_start_keeps_the_nominal_label():
    times = [datetime(2022, 1, 3, tzinfo=UTC) + timedelta(days=index) for index in range(0, 4 * 365, 1)]
    one, three = (history_windows.describe(times, years, minimum_observations=20) for years in (1, 3))
    assert (one["coverage"], one["label"]) == ("full", "1-year")
    assert (three["coverage"], three["label"]) == ("full", "3-year")
    eighteen_months = [START - timedelta(days=548) + timedelta(days=index) for index in range(549)]
    one, three = (history_windows.describe(eighteen_months, years, minimum_observations=20) for years in (1, 3))
    assert one["label"] == "1-year" and three["label"] == "18-month"


def test_monthly_history_starting_at_the_window_edge_counts_as_full():
    months = list(pd.date_range("2023-12-31", periods=37, freq="ME", tz="UTC").to_pydatetime())
    window = history_windows.describe(months, 3, minimum_observations=12)
    assert window["coverage"] == "full" and window["label"] == "3-year"


def _estr_rows(days: int) -> list:
    return [
        _row(
            "EA-EUR",
            "EA.ECB.ESTR",
            SemanticRole.UNSECURED_OVERNIGHT,
            START + timedelta(days=index),
            200 + (index % 7),
            source="ecb_benchmark",
            currency="EUR",
            area="EA",
            jurisdictions=("DE",),
        )
        for index in range(days)
    ]


def _atlas(rows):
    pack = default_registry().get("EA-EUR")
    cutoff = rows[-1].knowledge_time + timedelta(hours=1)
    return build_global_money_market_atlas((pack,), {pack.market_id: rows}, as_of=cutoff)


def test_atlas_labels_a_six_week_market_by_its_observed_span():
    out = _atlas(_estr_rows(43))
    market = out["markets"][0]
    metric = market["benchmark"]

    assert metric["percentile_3y"] is not None and metric["robust_z_1y"] is not None
    assert metric["percentile_window"] == "6-week"
    assert metric["robust_z_window"] == "6-week"
    window = metric["statistics_window"]["three_year"]
    assert window["coverage"] == "partial" and window["observed_days"] == 42
    assert "insufficient history below 20 observations or 28 elapsed days" in metric["statistics_window"]["labels"]
    assert "6-week history (the 3-year window is not yet filled)" in market["quant_read"]
    assert "(6-week window)" in market["quant_read"]
    assert "3-year history" not in market["quant_read"]
    assert out["strongest_divergence"]["robust_z_window"] == "6-week"
    assert "window_labels" in out["methodology"]


def test_atlas_withholds_statistics_below_the_minimum_span():
    rows = _estr_rows(25)  # 25 daily observations over 24 days
    market = _atlas(rows)["markets"][0]
    metric = market["benchmark"]

    assert metric["value"] is not None
    assert metric["robust_z_1y"] is None and metric["percentile_3y"] is None
    assert metric["percentile_window"] == "insufficient history"
    assert metric["statistics_window"]["one_year"]["coverage"] == "insufficient_history"
    assert "too short for a stable own-market percentile" in market["quant_read"]


def test_money_market_cards_label_their_windows():
    short = pd.Series(
        [5.0 + (index % 5) / 100 for index in range(30)],
        index=pd.date_range("2026-05-01", periods=30, freq="7D"),
    )
    card = money_market._card(
        metric_id="test.weekly", label="Weekly test", series=short, unit="%",
        cadence="weekly", source="test", explanation="test",
    )
    assert card["percentile_3y"] is not None and card["robust_z_1y"] is not None
    assert card["percentile_window"] == "6-month" and card["robust_z_window"] == "6-month"

    long = pd.Series(
        [5.0 + (index % 11) / 100 for index in range(1200)],
        index=pd.bdate_range("2022-01-03", periods=1200),
    )
    card = money_market._card(
        metric_id="test.daily", label="Daily test", series=long, unit="%",
        cadence="daily", source="test", explanation="test",
    )
    assert card["percentile_window"] == "3-year" and card["robust_z_window"] == "1-year"

    thin = long.iloc[-45:]
    card = money_market._card(
        metric_id="test.thin", label="Thin test", series=thin, unit="%",
        cadence="daily", source="test", explanation="test",
    )
    assert card["percentile_3y"] is None and card["percentile_window"] == "insufficient history"
    assert card["robust_z_1y"] is not None and card["robust_z_window"] == "8-week"

    assert {"percentile_window", "robust_z_window"} <= public_rights._CARD_FIELDS
