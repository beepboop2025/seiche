"""Interactive views for assistants that can draw one inside the chat (the
MCP Apps standard, version 2026-01-26).

A view is one self-contained page the chat app shows beside a tool's answer.
It gets that answer as a message and loads nothing itself: it declares no
outside address, so the app gives it no network. An assistant that cannot draw
ignores the pointer and reads the same text as before.

The funding answer promises no chart history and keeps that promise. The days
its view draws go in the result's _meta block, which the standard hands to the
page and keeps from the model. They are the public board's own charts, under
the board's own rights decision, and are refused whole when that decision, a
column or a date does not hold. The currency view draws its answer and needs
nothing more.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

MIME = "text/html;profile=mcp-app"
# Chat apps keep a view by its address: a changed page needs the next number.
FUNDING, CURRENCIES = "ui://funding/v1.html", "ui://currencies/v1.html"
VIEWS = {
    CURRENCIES: ("currencies.html", "One currency pair, day by day",
                 "A currency pair's published reference rates on one line, and how far every other currency moved."),
    FUNDING: ("funding.html", "Dollar funding, day by day",
              "What overnight cash cost, how much changed hands and where cash sat, on every published day."),
}
TOOL_VIEWS = {"money_market_context": FUNDING, "market_workbench": CURRENCIES}
RENDERING = {"ui": {"prefersBorder": False}}  # no address declared: no network at all
BESIDE = "info.seiche/view"  # the key of the block only the page reads

# The board's three charts, and what each column is called on the clock.
CHARTS = {
    "policy": {"sofr_pct": "again", "iorb_pct": "fed", "sofr_minus_iorb_bp": "gap"},
    "sofr_distribution": {"p01_pct": "low", "rate_pct": "rate", "p99_pct": "high", "volume_b": "lent"},
    "liquidity": {"reserves_b": "reserves", "tga_b": "treasury", "on_rrp_b": "parked", "srf_b": "backstop"},
}
MOST_DAYS = 366


def tool_meta(name: str) -> dict[str, Any]:
    """The pointer a tool's listing carries when its answer has a view."""
    return {"_meta": {"ui": {"resourceUri": TOOL_VIEWS[name]}}} if name in TOOL_VIEWS else {}


def listed() -> list[dict[str, Any]]:
    return [{"uri": uri, "name": Path(file).stem, "title": title, "description": about,
             "mimeType": MIME, "_meta": RENDERING} for uri, (file, title, about) in VIEWS.items()]


@lru_cache(maxsize=None)
def page(file: str) -> str:
    """One page with the files it names put in."""
    here = Path(__file__).parent
    return re.sub(r"/\*([a-z]+\.(?:css|js))\*/",
                  lambda named: (here / named[1]).read_text(encoding="utf-8").strip(),
                  (here / file).read_text(encoding="utf-8"))


def read(uri: Any) -> dict[str, Any] | None:
    """The resource behind one address, or None for any other address."""
    if not isinstance(uri, str) or uri not in VIEWS:
        return None
    return {"contents": [{"uri": uri, "mimeType": MIME, "text": page(VIEWS[uri][0]), "_meta": RENDERING}]}


def _dated(chart: object, names: Mapping[str, str]) -> dict[date, dict[str, float | None]] | None:
    """One published chart as dated rows, or None when a column is missing, a
    date runs backwards or a value is not a number."""
    columns, rows = (chart.get("columns"), chart.get("rows")) if isinstance(chart, Mapping) else (None, None)
    if not isinstance(columns, list) or not isinstance(rows, list) or len(rows) < 2 or not {"date", *names} <= set(columns):
        return None
    where = [columns.index(name) for name in ("date", *names)]
    read_rows: dict[date, dict[str, float | None]] = {}
    last = date.min
    for row in rows:
        if not isinstance(row, list) or len(row) != len(columns):
            return None
        stamp, *values = (row[index] for index in where)
        try:
            day = date.fromisoformat(stamp)
        except (TypeError, ValueError):
            return None
        if day <= last or any(value is not None and (type(value) not in (int, float) or not math.isfinite(value))
                              for value in values):
            return None
        read_rows[day] = dict(zip(names.values(), values, strict=True))
        last = day
    return read_rows


def funding_days(desk: object) -> dict[str, Any] | None:
    """The public funding desk as days on one clock, or None. A day without a
    published figure stays empty: nothing is filled in or carried forward."""
    if (not isinstance(desk, Mapping) or desk.get("schema") != "seiche.money-market-desk.v1" or desk.get("ok") is not True
            or not isinstance(desk.get("publication_projection"), Mapping)
            or desk["publication_projection"].get("status") != "public" or not isinstance(desk.get("charts"), Mapping)):
        return None
    charts = [_dated(desk["charts"].get(name), names) for name, names in CHARTS.items()]
    if not all(charts):
        return None
    # The clock runs over the days all three charts can cover, to the newest day of any of them.
    end = max(max(rows) for rows in charts)
    start = max(end - timedelta(MOST_DAYS - 1), *(min(rows) for rows in charts))
    days = (end - start).days + 1
    if days < 28:
        return None
    clock: dict[str, Any] = {name: [rows.get(start + timedelta(n), {}).get(name) for n in range(days)]
                             for rows, names in zip(charts, CHARTS.values(), strict=True) for name in names.values()}
    # Two charts carry the same overnight rate. If they disagree, neither is drawn.
    again = clock.pop("again")
    if (sum(value is not None for value in clock["rate"]) < 10
            or any(a is not None and b is not None and abs(a - b) > 0.0051 for a, b in zip(again, clock["rate"], strict=True))):
        return None
    # Bank reserves are published as the average of the seven days that end then.
    weekly = clock["reserves"]
    clock["reserves"] = [next((value for value in weekly[n:n + 7] if value is not None), None) for n in range(days)]
    return {"schema": "seiche.view.funding.v1", "from": start.isoformat(), "days": days, **clock}
