"""Label own-history statistics by the window they actually rest on.

A statistic named for a one-year or three-year window is only that when the
history reaches back that far. A market whose collection began six weeks ago
has six weeks of history, so its robust z and percentile describe six weeks,
whatever the field is called. :func:`describe` reports the window a statistic
really covers:

* ``full``: the history reaches the nominal start, so the nominal label holds.
* ``partial``: enough observations over enough elapsed time for a statistic,
  but the history starts after the nominal start. The label is the observed
  span, for example ``6-week``.
* ``insufficient_history``: fewer observations, or a shorter span, than the
  minimum. No statistic is published for that window.

Field names such as ``percentile_3y`` stay for compatibility; read the label.
"""
from __future__ import annotations

import statistics
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

FULL = "full"
PARTIAL = "partial"
INSUFFICIENT = "insufficient_history"
INSUFFICIENT_LABEL = "insufficient history"
MINIMUM_SPAN_DAYS = 28


def years_before(moment: datetime, years: int) -> datetime:
    try:
        return moment.replace(year=moment.year - years)
    except ValueError:
        # 29 February maps to the last valid day of February.
        return moment.replace(year=moment.year - years, day=28)


def span_label(days: int) -> str:
    """A plain label for an observed span, rounded down so it never overstates."""

    days = max(int(days), 0)
    if days < 14:
        return f"{days}-day"
    if days < 91:
        return f"{days // 7}-week"
    return f"{int(days // 30.4375)}-month"


def describe(
    times: Iterable[datetime],
    years: int,
    *,
    minimum_observations: int,
    minimum_days: int = MINIMUM_SPAN_DAYS,
    dates: bool = True,
) -> dict[str, Any]:
    """Describe the trailing ``years`` window ending at the latest observation.

    ``times`` are the observation times of the whole retained history, so the
    function can tell whether anything precedes the nominal start. With
    ``dates=False`` the dates are left out, for surfaces that withhold them.
    """

    ordered = sorted(times)
    nominal = f"{years}-year"
    out: dict[str, Any] = {
        "nominal": nominal,
        "label": INSUFFICIENT_LABEL,
        "coverage": INSUFFICIENT,
        "from": None,
        "through": None,
        "observed_from": None,
        "observed_days": 0,
        "observations": 0,
        "minimum_observations": minimum_observations,
        "minimum_days": minimum_days,
    }
    if ordered:
        end = ordered[-1]
        start = years_before(end, years)
        inside = [moment for moment in ordered if moment >= start]
        observed_from = inside[0]
        observed_days = (end - observed_from).days
        gaps = [(later - earlier).total_seconds() / 86400 for earlier, later in zip(ordered, ordered[1:])]
        spacing = statistics.median(gaps) if gaps else 0.0
        # The history covers the nominal window when it starts before, or
        # within about one native observation interval after, its start.
        reaches_start = ordered[0] <= start + timedelta(days=max(7.0, 1.5 * spacing))
        if len(inside) < minimum_observations or observed_days < minimum_days:
            coverage, label = INSUFFICIENT, INSUFFICIENT_LABEL
        elif reaches_start:
            coverage, label = FULL, nominal
        else:
            coverage, label = PARTIAL, span_label(observed_days)
        out.update(
            label=label,
            coverage=coverage,
            observed_days=observed_days,
            observations=len(inside),
            **{
                "from": start.isoformat(),
                "through": end.isoformat(),
                "observed_from": observed_from.isoformat(),
            },
        )
    if not dates:
        for key in ("from", "through", "observed_from"):
            out.pop(key)
    return out


def usable(window: dict[str, Any]) -> bool:
    return window.get("coverage") in {FULL, PARTIAL}


def phrase(window: dict[str, Any]) -> str:
    """Words for prose: ``its own 3-year history`` or ``its own 6-week history
    (the 3-year window is not yet filled)``."""

    if window.get("coverage") == FULL:
        return f"its own {window['label']} history"
    if window.get("coverage") == PARTIAL:
        return f"its own {window['label']} history (the {window['nominal']} window is not yet filled)"
    return f"its own history ({INSUFFICIENT_LABEL})"
