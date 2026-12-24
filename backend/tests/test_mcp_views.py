"""The drawings a chat app can show beside a Seiche answer: served as declared,
self-contained, and never a way around the rights decision or the promise that
the funding answer carries no chart history."""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from datetime import date, timedelta

import pytest

from seiche import assemble, mcp_server as mcp, mcp_views as views
from seiche.engines import money_market
from test_per_engine_projection import _direct_desk, provenance

PAGES = {uri: views.page(file) for uri, (file, _, _) in views.VIEWS.items()}
NAMES = {column: name for columns in views.CHARTS.values() for column, name in columns.items()}


@pytest.fixture(scope="module")
def desk():
    return _direct_desk()


@pytest.fixture
def serve(monkeypatch, desk):
    """Serves one completed snapshot the way the assembler does; returns a function that swaps it."""
    monkeypatch.setitem(mcp._cache, "snap", None)
    monkeypatch.setitem(mcp._cache, "at", 0.0)
    monkeypatch.setattr(mcp, "_view_days", None)
    monkeypatch.setattr(assemble, "cached_snapshot_was_rebuilt", lambda: True)
    monkeypatch.setattr(assemble, "restore_cached_snapshot", lambda: None)
    monkeypatch.setattr(money_market, "refresh_for_evaluation", lambda value, **_: copy.deepcopy(value))

    def put(rows=None, **change):
        snapshot = {"generated_at": "2026-12-23T22:00:00+00:00", "engines": {"money_market": copy.deepcopy(desk)},
                    "provenance": provenance() if rows is None else rows, **change}
        monkeypatch.setattr(assemble, "cached_snapshot", lambda: snapshot)
        return snapshot

    put()
    return put


def ask(method: str, params: dict | None = None, public: bool = True) -> dict:
    return mcp.dispatch({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, public=public)


def call(section: str = "summary") -> dict:
    result = ask("tools/call", {"name": "money_market_context", "arguments": {"section": section}})["result"]
    assert "isError" not in result, result
    return result


def public_desk(desk: dict, change=lambda charts: None) -> dict:
    changed = {**copy.deepcopy(desk), "publication_projection": {"status": "public"}}
    change(changed["charts"])
    return changed


@pytest.mark.parametrize("public", [True, False])
def test_only_a_tool_with_a_view_points_to_one_and_every_pointer_opens(public):
    pointers = {tool["name"]: tool["_meta"]["ui"]["resourceUri"]
                for tool in ask("tools/list", public=public)["result"]["tools"] if "_meta" in tool}
    assert pointers == views.TOOL_VIEWS and set(pointers) == {"money_market_context", "market_workbench"}
    listed = {row["uri"]: row for row in ask("resources/list", public=public)["result"]["resources"]}
    assert set(listed) == set(pointers.values()) == {"ui://funding/v1.html", "ui://currencies/v1.html"}
    for uri, row in listed.items():
        [page] = ask("resources/read", {"uri": uri}, public=public)["result"]["contents"]
        assert page["uri"] == uri and page["mimeType"] == row["mimeType"] == "text/html;profile=mcp-app"
        assert page["text"].startswith("<!doctype html>") and page["_meta"] == {"ui": {"prefersBorder": False}}
    offered = ask("initialize", {"protocolVersion": "2025-11-25"}, public=public)["result"]["capabilities"]
    assert offered["resources"] == {"listChanged": False, "subscribe": False}


@pytest.mark.parametrize("uri", ["ui://funding/v2.html", "ui://funding/../__init__.py", "seiche://missing", None, ["ui://funding/v1.html"]])
def test_an_unknown_address_is_refused(uri):
    assert ask("resources/read", {"uri": uri})["error"]["code"] == mcp.INVALID_PARAMS


def test_reading_a_page_spends_no_call():
    assert not {"resources/list", "resources/read"} & mcp.BILLABLE_METHODS


@pytest.mark.parametrize("section", sorted(mcp.USD_DESK_SELECTORS))
def test_the_answer_keeps_its_promise_and_the_days_go_beside_it(serve, monkeypatch, section):
    result = call(section)
    monkeypatch.setattr(mcp, "_beside", lambda *_: {})
    assert {key: result[key] for key in result if key != "_meta"} == call(section)
    assert result["structuredContent"]["chart_history_included"] is False and "charts" not in result["structuredContent"]
    assert set(result["_meta"]) == {views.BESIDE} and result["_meta"][views.BESIDE]["schema"] == "seiche.view.funding.v1"


def test_every_drawn_figure_is_the_boards_own_on_its_own_day(serve, desk):
    sent = call()["_meta"][views.BESIDE]
    start = date.fromisoformat(sent["from"])
    for name, columns in views.CHARTS.items():
        chart = desk["charts"][name]
        for column in columns:
            if NAMES[column] in ("again", "reserves"):
                continue
            at = chart["columns"].index(column)
            published = {row[0]: row[at] for row in chart["rows"]}
            assert len(sent[NAMES[column]]) == sent["days"]
            for n, value in enumerate(sent[NAMES[column]]):
                day = (start + timedelta(n)).isoformat()
                assert value == published.get(day), (column, day)
    assert any((start + timedelta(n)).weekday() == 5 for n in range(sent["days"]))
    assert all(sent["rate"][n] is None for n in range(sent["days"]) if (start + timedelta(n)).weekday() >= 5)


def test_bank_reserves_cover_the_seven_days_their_average_covers(desk):
    def weekly(charts):
        chart = charts["liquidity"]
        at = chart["columns"].index("reserves_b")
        for row in chart["rows"]:
            row[at] = row[at] if date.fromisoformat(row[0]).weekday() == 2 else None

    changed = public_desk(desk, weekly)
    sent, chart = views.funding_days(changed), changed["charts"]["liquidity"]
    weeks = {date.fromisoformat(row[0]): row[chart["columns"].index("reserves_b")] for row in chart["rows"]
             if row[chart["columns"].index("reserves_b")] is not None}
    start = date.fromisoformat(sent["from"])
    for n, value in enumerate(sent["reserves"]):
        day = start + timedelta(n)
        assert value == next((held for end, held in weeks.items() if 0 <= (end - day).days < 7), None), day
    assert sent["reserves"][-1] is None                      # the last Wednesday has passed and the next is not out


@pytest.mark.parametrize("rows", [provenance(fred_copies=("SOFR",)), []])
def test_one_unproven_input_withholds_the_drawing_with_the_desk(serve, rows):
    serve(rows)
    result = call("all")
    assert "_meta" not in result
    assert (result["structuredContent"].get("publication_projection") or {}).get("status") != "public"


def test_the_days_come_from_the_snapshot_of_the_answer_or_not_at_all(serve, monkeypatch):
    answer = call()["structuredContent"]
    assert mcp._beside("money_market_context", answer)
    newer = serve(generated_at="2026-12-24T22:00:00+00:00")
    assert mcp._beside("money_market_context", answer)       # what the answer read is still in memory
    mcp._cache["snap"] = newer
    assert mcp._beside("money_market_context", answer) == {}
    mcp._cache["snap"] = None
    assert mcp._beside("money_market_context", answer) == {}
    monkeypatch.setattr(assemble, "cached_snapshot", lambda: None)
    empty = ask("tools/call", {"name": "money_market_context", "arguments": {}})["result"]
    assert empty["structuredContent"]["status"] == "unavailable" and "_meta" not in empty


def test_the_days_are_worked_out_once_for_each_snapshot(serve, monkeypatch):
    read, once = [], views.funding_days
    monkeypatch.setattr(views, "funding_days", lambda desk: read.append(1) or once(desk))
    assert call()["_meta"] == call("all")["_meta"] and len(read) == 1
    serve(generated_at="2026-12-24T22:00:00+00:00")
    assert "_meta" in call() and len(read) == 2
    serve(provenance(fred_copies=("SOFR",)))
    assert "_meta" not in call() and "_meta" not in call() and len(read) == 2


def test_other_sections_and_other_tools_get_nothing_beside_them(serve):
    assert not mcp.USD_DESK_SELECTORS & {"india", "india_states", "countries", *mcp.RATES_SECTION_ARGUMENTS}
    for section in ("sources", "methodology", "diagnostics"):
        assert "_meta" not in call(section)
    assert mcp._beside("market_workbench", {"selection": "summary"}) == {}
    assert mcp._beside("money_market_context", {"selection": "ecb"}) == {}


def test_a_fault_in_the_extra_never_costs_the_answer(serve, monkeypatch, capsys):
    def broken(_desk):
        raise RuntimeError("private detail")

    monkeypatch.setattr(views, "funding_days", broken)
    result = call()
    assert result["structuredContent"]["ok"] is True and "_meta" not in result
    said = capsys.readouterr().err
    assert "mcp view beside money_market_context left out: RuntimeError" in said and "private detail" not in said


def _set(chart, column, change):
    def edit(charts):
        at = charts[chart]["columns"].index(column)
        for n, row in enumerate(charts[chart]["rows"]):
            row[at] = change(n, row[at])
    return edit


@pytest.mark.parametrize("change", [
    pytest.param(lambda charts: charts.pop("liquidity"), id="a chart is missing"),
    pytest.param(lambda charts: charts["policy"]["columns"].__setitem__(3, "other"), id="a column is missing"),
    pytest.param(lambda charts: charts["policy"]["rows"].reverse(), id="dates run backwards"),
    pytest.param(lambda charts: charts["policy"]["rows"].__setitem__(5, charts["policy"]["rows"][4]), id="a date twice"),
    pytest.param(lambda charts: charts["policy"]["rows"][3].__setitem__(0, "soon"), id="not a date"),
    pytest.param(lambda charts: charts["policy"]["rows"][3].pop(), id="a short row"),
    pytest.param(_set("liquidity", "tga_b", lambda n, value: "700" if n == 4 else value), id="a figure as text"),
    pytest.param(_set("liquidity", "tga_b", lambda n, value: float("nan") if n == 4 else value), id="not a number"),
    pytest.param(_set("liquidity", "tga_b", lambda n, value: True if n == 4 else value), id="a yes for a figure"),
    pytest.param(_set("policy", "sofr_pct", lambda n, value: value + (0.2 if n == 9 else 0)), id="two charts disagree on the rate"),
    pytest.param(_set("sofr_distribution", "rate_pct", lambda n, value: value if n < 5 else None), id="almost no rates"),
    pytest.param(lambda charts: [chart.update(rows=chart["rows"][-10:]) for chart in charts.values()], id="too short"),
])
def test_a_record_that_does_not_hold_is_refused_whole(desk, change):
    assert views.funding_days(public_desk(desk)) is not None
    assert views.funding_days(public_desk(desk, change)) is None


@pytest.mark.parametrize("change", [{"schema": "seiche.money-market-desk.v2"}, {"ok": False}, {"charts": None}, {"publication_projection": None},
                                    {"publication_projection": {"status": "card_projection"}}])
def test_only_a_public_desk_is_read(desk, change):
    assert views.funding_days({**public_desk(desk), **change}) is None
    assert views.funding_days(None) is None and views.funding_days({}) is None


def test_a_long_record_is_cut_to_its_last_year(desk):
    def longer(charts):
        for chart in charts.values():
            first = date.fromisoformat(chart["rows"][0][0])
            chart["rows"] = [[(first - timedelta(n)).isoformat(), *chart["rows"][0][1:]] for n in range(500, 0, -1)] + chart["rows"]

    sent = views.funding_days(public_desk(desk, longer))
    assert sent["days"] == views.MOST_DAYS and {len(value) for value in sent.values() if isinstance(value, list)} == {views.MOST_DAYS}
    assert len(json.dumps(sent, separators=(",", ":"))) < 32_000


def test_the_currency_page_reads_fields_its_answer_has():
    from seiche import market_workbench as wb

    row, history = wb._pair("USD", "INR", {"USD": {"2026-12-22": 1.1, "2026-12-23": 1.2}, "INR": {"2026-12-22": 100.0, "2026-12-23": 101.0}},
                            {}, mcp.datetime.fromisoformat("2026-12-24T12:00:00+00:00"), "ecb")
    page = PAGES[views.CURRENCIES]
    assert set(history[0]) == {"date", "value"} and {"quote_currency", "value"} <= set(row)
    assert [int(n) for n in re.search(r"const PERIODS = \[([\d, ]+)\]", page).group(1).split(",")] == [
        int(key.split("_")[1][:-3]) for key in row if re.fullmatch(r"change_\d+obs_pct", key)]


@pytest.mark.parametrize("uri", sorted(PAGES))
def test_a_page_loads_nothing_and_writes_words_as_text(uri, tmp_path):
    page = PAGES[uri]
    for risky in ("src=", "href=", "@import", "url(", "fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "import(", "innerHTML",
                  "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "localStorage", "document.cookie", "[data.method]"):
        assert risky not in page, risky
    links = set(re.findall(r"https?://[^\s\"'`<]+", page)) - {"http://www.w3.org/2000/svg"}
    assert links <= {"https://seiche.info/", "https://seiche.info/markets/forex/"}
    assert not re.search("[\u2013\u2014]", page) and "\\u2014" not in page and "\\u2013" not in page
    assert not re.search(r"/\*[a-z]+\.(css|js)\*/", page) and len(page.encode("utf-8")) < 40_000
    assert f'const KEY = "{views.BESIDE}"' in page
    if shutil.which("node"):
        (tmp_path / "page.js").write_text(page.split("<script>")[1].split("</script>")[0], encoding="utf-8")
        subprocess.run(["node", "--check", str(tmp_path / "page.js")], check=True, capture_output=True, timeout=30)
