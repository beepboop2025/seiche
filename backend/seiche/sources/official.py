"""Official/open production adapters for monetary-area packs.

Each adapter is independently schedulable.  This module contains source
vocabulary and endpoint details; neither the market-neutral observation
contract nor the universal kernel imports it.
"""

from __future__ import annotations

import asyncio
import calendar as civil_calendar
import csv
import grp
import hashlib
import hmac
import html
import io
import json
import logging
import os
import re
import stat
import urllib.parse
import zipfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from seiche.domain.observation import QualityState
from seiche.markets.registry import MarketRegistry, default_registry
from seiche.repository import MarketRepository
from seiche.sources.base import SourcePolicyUnavailableError
from seiche.sources.canonical import (
    FetchedDocument,
    FunctionalCanonicalAdapter,
    ParsedPoint,
    PublicationTimePolicy,
    get_documents,
)

USER_AGENT = "Seiche/0.9 (+https://seiche.info; official-data research collector)"

_HKMA_LIQUIDITY_URI = (
    "https://api.hkma.gov.hk/public/market-data-and-statistics/"
    "daily-monetary-statistics/daily-figures-interbank-liquidity"
)
_HKMA_RETRY_DELAYS_SECONDS = (1.0, 2.0)
_sleep = asyncio.sleep

_BOK_ECOS_BASE_URI = "https://ecos.bok.or.kr/api/StatisticSearch"
_BOK_ECOS_API_KEY_ENV = "SEICHE_BOK_ECOS_API_KEY"
_BOK_ECOS_PAGE_SIZE = 10_000
_BOK_ECOS_CREDENTIAL_URI_RE = re.compile(
    r"(https://ecos\.bok\.or\.kr/api/StatisticSearch/)[^/\s\"']+"
)
_BOK_ECOS_SERIES = {
    "KR.BOK.BASE_RATE": ("722Y001", "0101000"),
    "KR.BOK.CALL_OVERNIGHT_ALL": ("817Y002", "010101000"),
}

_CFETS_TERMS_URI = "https://www.chinamoney.com.cn/english/svcmds/"
_CFETS_SCHEMA_ENDPOINT = (
    "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/currency/"
    "fdr-settings.json"
)
_CFETS_FDR007_ENDPOINT = (
    "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/currency/"
    "fdr-chrt.csv"
)
_CFETS_SHIBOR_ON_ENDPOINT = (
    "https://www.chinamoney.com.cn/ags/ms/cm-u-bk-shibor/ShiborHis"
)
_CFETS_APPROVAL_PATH_ENV = "SEICHE_CFETS_APPROVAL_PATH"
_CFETS_APPROVAL_SHA256_ENV = "SEICHE_CFETS_APPROVAL_SHA256"
_CFETS_APPROVAL_CANONICAL_PATH = Path("/etc/seiche/cfets-approval.conf")
_CFETS_LICENCE_EVIDENCE_CANONICAL_PATH = Path(
    "/etc/seiche/cfets-licence-evidence.pdf"
)
_CFETS_APPROVAL_GROUP = "seiche"
_CFETS_APPROVAL_MODE = 0o640
_CFETS_APPROVAL_MAX_BYTES = 4096
_CFETS_LICENCE_EVIDENCE_MAX_BYTES = 16 * 1024 * 1024
_CFETS_MAX_LICENSE_REVIEW_DAYS = 366
_CFETS_FDR_CHART_COLUMNS = (
    "date",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "FDR001",
    "FDR007",
    "FDR014",
)
_CFETS_FDR_GRAPH_IDS = ("FDR001", "FDR007", "FDR014")
_CFETS_RETAINED_PROJECTION_SCHEMA = "seiche.cfets-retained-projection.v1"
_CFETS_RETAINED_PROJECTION_COLUMNS = ("event_date", "value")
_CFETS_APPROVAL_FIXED_FIELDS = {
    "schema": "seiche.cfets-approval.v2",
    "publisher": "China Foreign Exchange Trade System",
    "endpoints": ",".join(
        (
            _CFETS_SCHEMA_ENDPOINT,
            _CFETS_FDR007_ENDPOINT,
            _CFETS_SHIBOR_ON_ENDPOINT,
        )
    ),
    "upstream_products": "FDR007,SHIBOR_ON",
    "canonical_outputs": "CN.CFETS.FDR007,CN.CFETS.SHIBOR_ON",
    "collection_scope": "automated_bounded_fdr007_and_shibor_on_history",
    "permitted_use": "internal_research_only",
    "publication": "prohibited",
    "raw_response_retention": "prohibited",
    "retained_projection": "event_date,value",
}
_CFETS_APPROVAL_FIELDS = frozenset(
    {
        *_CFETS_APPROVAL_FIXED_FIELDS,
        "licence_evidence_path",
        "licence_evidence_sha256",
        "valid_until",
    }
)
_CFETS_RIGHTS_GENERATION_KEY = "seiche-rights-generation"


def _redact_bok_ecos_credential(value: object, api_key: str | None = None) -> str:
    """Remove an ECOS path credential before text crosses a diagnostic boundary."""

    text = str(value)
    key = api_key or os.getenv(_BOK_ECOS_API_KEY_ENV, "").strip()
    if key:
        text = text.replace(key, "REDACTED")
    return _BOK_ECOS_CREDENTIAL_URI_RE.sub(r"\1REDACTED", text)


class _BOKECOSLogRedactionFilter(logging.Filter):
    """Sanitize httpx's INFO request line before any handler can persist it."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _redact_bok_ecos_credential(message)
        if record.exc_info is not None:
            rendered = logging.Formatter().formatException(record.exc_info)
            safe_rendered = _redact_bok_ecos_credential(rendered)
            if safe_rendered != rendered:
                redacted = f"{redacted}\n{safe_rendered}"
                record.exc_info = None
                record.exc_text = None
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


_BOK_ECOS_LOG_REDACTION_FILTER = _BOKECOSLogRedactionFilter()
logging.getLogger("httpx").addFilter(_BOK_ECOS_LOG_REDACTION_FILTER)

_RBNZ_B2_XLSX_URI = (
    "https://www.rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/"
    "series/b/b2/hb2-daily-close.xlsx"
)
_RBNZ_B2_PAGE_URI = (
    "https://www.rbnz.govt.nz/en/statistics/series/exchange-and-interest-rates/"
    "wholesale-interest-rates"
)
_RBNZ_XLSX_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
_RBNZ_TERMS_URI = "https://www.rbnz.govt.nz/about-our-site/terms-of-use"
_RBNZ_ACCESS_APPROVAL_SHA256_ENV = "SEICHE_RBNZ_ACCESS_APPROVAL_SHA256"
_RBNZ_ACCESS_APPROVAL_VALID_UNTIL_ENV = "SEICHE_RBNZ_ACCESS_APPROVAL_VALID_UNTIL"
_RBNZ_ALLOWED_HOSTS = frozenset({"rbnz.govt.nz", "www.rbnz.govt.nz"})
_RBNZ_MAX_BODY_BYTES = 8 * 1024 * 1024
_RBNZ_MAX_XLSX_MEMBERS = 256
_RBNZ_MAX_XLSX_EXPANDED_BYTES = 64 * 1024 * 1024
_RBNZ_MAX_WORKBOOK_SHEETS = 16
_RBNZ_MAX_WORKBOOK_ROWS = 50_000
_RBNZ_MAX_WORKBOOK_COLUMNS = 256
_RBNZ_MAX_WORKBOOK_CELLS = 400_000
_RBNZ_MAX_APPROVAL_REVIEW_DAYS = 366
_RBNZ_TOTAL_RESPONSE_TIMEOUT_SECONDS = 90.0


class RBNZSourceUnavailableError(RuntimeError):
    """Both official RBNZ representations were unavailable or unusable."""


class RBNZAccessPolicyUnavailableError(
    RBNZSourceUnavailableError,
    SourcePolicyUnavailableError,
):
    """RBNZ access was withheld locally before any source request."""


class BOKECOSAccessPolicyUnavailableError(SourcePolicyUnavailableError):
    """BOK ECOS collection was withheld before any credential-bearing request."""


class BOKECOSSourceError(RuntimeError):
    """A credential-safe BOK ECOS source failure suitable for public faults."""


class CFETSAccessPolicyUnavailableError(SourcePolicyUnavailableError):
    """CFETS value collection was withheld before any source request."""


@dataclass(frozen=True, slots=True)
class _CFETSApproval:
    artifact_sha256: str
    valid_until: date

    @property
    def rights_generation(self) -> str:
        return f"cfets-approval-v2-{self.artifact_sha256[:16]}"


def _bok_ecos_api_key() -> str:
    """Return a non-sample ECOS key without ever placing it in diagnostics."""

    key = os.getenv(_BOK_ECOS_API_KEY_ENV, "").strip()
    if not key:
        raise BOKECOSAccessPolicyUnavailableError(
            f"BOK ECOS API key is required via {_BOK_ECOS_API_KEY_ENV}; "
            "no source request was made"
        )
    # ECOS' public ``sample`` key is deliberately capped at ten rows and can
    # silently turn a daily collection into an incomplete window. Production
    # collection therefore requires the individually issued alphanumeric key.
    if key.casefold() == "sample" or not re.fullmatch(r"[A-Za-z0-9]{8,128}", key):
        raise BOKECOSAccessPolicyUnavailableError(
            f"{_BOK_ECOS_API_KEY_ENV} must contain an issued BOK ECOS API key; "
            "the sample key is not a production credential"
        )
    return key


def _require_bok_ecos_api_key() -> None:
    _bok_ecos_api_key()


def bounded_date_windows(
    start: date,
    end: date,
    *,
    maximum_days: int,
) -> tuple[tuple[date, date], ...]:
    """Return non-overlapping inclusive windows within an upstream limit."""

    if maximum_days < 1:
        raise ValueError("maximum_days must be positive")
    if start > end:
        return ()
    windows = []
    cursor = start
    while cursor <= end:
        window_end = min(cursor + timedelta(days=maximum_days - 1), end)
        windows.append((cursor, window_end))
        cursor = window_end + timedelta(days=1)
    return tuple(windows)


def _number(value: object) -> Decimal | None:
    text = str(value).strip().replace(",", "")
    if text in {"", ".", "-", "NA", "N/A", "ND", "None", "nan"}:
        return None
    try:
        parsed = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    return parsed if parsed.is_finite() else None


def _date(value: object, *formats: str) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T.*)?", text):
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            pass
    return None


def _row_evidence(label: str, values: object) -> bytes:
    return json.dumps(
        {"label": label, "row": values},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def parse_fred_csv(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    instrument_id = document.label
    text = document.payload.decode("utf-8-sig")
    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("FRED CSV contains no data rows")
    points: list[ParsedPoint] = []
    for raw_line in lines[1:]:
        row = next(csv.reader([raw_line]))
        if len(row) < 2:
            continue
        event_day = _date(row[0], "%Y-%m-%d")
        value = _number(row[1])
        if event_day is None or value is None:
            continue
        points.append(
            ParsedPoint(
                instrument_id,
                event_day,
                value,
                raw_line.encode("utf-8"),
            )
        )
    if not points:
        raise ValueError("FRED CSV contains no numeric observations")
    return tuple(points)


# The rate and total volume keep this generic parser so their stored evidence
# never changes; the distribution series added on 2026-11-13 use the strict EST
# parser in seiche.sources.rates_sources.
_ECB_BENCHMARK_LEGACY_LABELS = frozenset({"EA.ECB.ESTR", "EA.ECB.ESTR_VOLUME"})


def parse_ecb_benchmark(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    if document.label in _ECB_BENCHMARK_LEGACY_LABELS:
        return parse_ecb_csv(document)
    from seiche.sources.rates_sources import parse_ecb_est
    return parse_ecb_est(document)


def parse_ecb_csv(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    text = document.payload.decode("utf-8-sig")
    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("ECB SDMX CSV contains no data rows")
    header = next(csv.reader([lines[0]]))
    points: list[ParsedPoint] = []
    for raw_line in lines[1:]:
        values = next(csv.reader([raw_line]))
        if len(values) != len(header):
            continue
        row = dict(zip(header, values, strict=True))
        event_day = _date(row.get("TIME_PERIOD", ""), "%Y-%m-%d")
        value = _number(row.get("OBS_VALUE"))
        if event_day is None or value is None:
            continue
        revision = str(row.get("OBS_STATUS") or "").strip() or None
        points.append(
            ParsedPoint(
                document.label,
                event_day,
                value,
                raw_line.encode("utf-8"),
                revision_id=(
                    f"ecb:{revision}:{event_day.isoformat()}" if revision else None
                ),
            )
        )
    if not points:
        raise ValueError("ECB SDMX CSV contains no numeric observations")
    return tuple(points)


ECB_EUROSYSTEM_TOTAL_ASSETS_KEY = "ILM.W.U2.C.T000000.Z5.Z01"
ECB_EUROSYSTEM_TOTAL_ASSETS_ID = "EA.ECB.EUROSYSTEM_TOTAL_ASSETS"
_ECB_ISO_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")
_ECB_PLAIN_NUMBER = re.compile(r"^\d+(?:\.\d+)?$")
_MAX_EUROSYSTEM_ASSETS = Decimal("100000000")


def parse_ecb_eurosystem_total_assets(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    """Eurosystem total assets from the ECB's weekly ILM series, in EUR millions.

    Each row must be the pinned series key, weekly, in euro with unit
    multiplier 6 (millions). One 2026 row omits the multiplier while its
    neighbours declare it, so a blank multiplier is accepted only beside a
    declared 6 and never with any other value. An ISO week is dated by its
    Friday, the reference date of the Eurosystem's weekly financial statement.
    Any other change fails closed.
    """

    text = document.payload.decode("utf-8-sig")
    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("ECB total assets CSV contains no data rows")
    header = next(csv.reader([lines[0]]))
    required = {"KEY", "FREQ", "TIME_PERIOD", "OBS_VALUE", "UNIT", "UNIT_MULT"}
    if not required <= set(header):
        raise ValueError("ECB total assets CSV header changed")
    points: list[ParsedPoint] = []
    multipliers: set[str] = set()
    seen: set[date] = set()
    for raw_line in lines[1:]:
        values = next(csv.reader([raw_line]))
        if len(values) != len(header):
            raise ValueError("ECB total assets CSV row reshaped")
        row = dict(zip(header, values, strict=True))
        if (row["KEY"], row["FREQ"], row["UNIT"]) != (ECB_EUROSYSTEM_TOTAL_ASSETS_KEY, "W", "EUR"):
            raise ValueError("ECB total assets series, frequency or currency changed")
        multipliers.add(row["UNIT_MULT"])
        week = _ECB_ISO_WEEK.match(row["TIME_PERIOD"])
        if week is None:
            raise ValueError("ECB total assets period is not an ISO week")
        try:
            day = date.fromisocalendar(int(week[1]), int(week[2]), 5)
        except ValueError as exc:
            raise ValueError("ECB total assets ISO week invalid") from exc
        if day in seen:
            raise ValueError("ECB total assets repeats a week")
        seen.add(day)
        raw_value = row["OBS_VALUE"]
        if raw_value == "":
            continue  # an unavailable week stays absent, never zero
        if not _ECB_PLAIN_NUMBER.match(raw_value):
            raise ValueError("ECB total assets value invalid")
        value = Decimal(raw_value)
        if not Decimal(0) < value < _MAX_EUROSYSTEM_ASSETS:
            raise ValueError("ECB total assets value out of bounds")
        evidence = json.dumps({
            "key": row["KEY"], "time_period": row["TIME_PERIOD"], "obs_value": raw_value,
            "obs_status": row.get("OBS_STATUS"), "unit": row["UNIT"], "unit_mult": "6",
        }, sort_keys=True, separators=(",", ":")).encode()
        points.append(ParsedPoint(
            ECB_EUROSYSTEM_TOTAL_ASSETS_ID, day, value, evidence,
            revision_id=(f"ecb:ILM-W-total-assets:{row['TIME_PERIOD']}:"
                         f"{hashlib.sha256(evidence).hexdigest()[:16]}"),
        ))
    if not multipliers <= {"6", ""} or "6" not in multipliers:
        raise ValueError("ECB total assets unit multiplier changed")
    if not points:
        raise ValueError("ECB total assets CSV contains no numeric observations")
    return tuple(sorted(points, key=lambda point: point.event_time))


def parse_ecb_liquidity(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    """Excess liquidity (daily, generic ECB CSV) and total assets (weekly, pinned)."""

    if document.label == ECB_EUROSYSTEM_TOTAL_ASSETS_ID:
        return parse_ecb_eurosystem_total_assets(document)
    return parse_ecb_csv(document)


def parse_boe_csv(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    text = document.payload.decode("utf-8-sig")
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        raise ValueError("Bank of England CSV contains no data rows")
    points: list[ParsedPoint] = []
    for raw_line in lines[1:]:
        row = next(csv.reader([raw_line]))
        if len(row) < 2:
            continue
        event_day = _date(row[0], "%d %b %Y", "%d/%b/%Y", "%Y-%m-%d")
        value = _number(row[1])
        if event_day is None or value is None:
            continue
        points.append(
            ParsedPoint(document.label, event_day, value, raw_line.encode("utf-8"))
        )
    if not points:
        raise ValueError("Bank of England CSV contains no numeric observations")
    return tuple(points)


# Bank of England series behind the declared boe_policy instruments other than
# Bank Rate, with a phrase their database description must contain. The OSF
# rates are reported per MPC maintenance period and labelled by the period's
# start date; reserves are the monthly average of Wednesday balances.
BOE_POLICY_XML_SERIES = {
    "GB.BOE.OSF_DEPOSIT": ("YWMB83C", "Operational Standing Facility rate - deposit"),
    "GB.BOE.OSF_LENDING": ("YWMB82C", "Operational Standing Facility rate - lending"),
    "GB.BOE.RESERVE_BALANCES": ("LPMBL22", "sterling reserves balance liabilities"),
}


def parse_boe_xml(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    """Parse one Bank of England database series from its XML export.

    The XML, unlike the CSV, carries each observation's LAST_UPDATED time.
    That is the source's own release clock. The database states it without
    a zone; it is read in the Bank's Europe/London time with estimated
    quality, never replaced by the capture time.
    """

    import xml.etree.ElementTree as ElementTree

    try:
        code, description = BOE_POLICY_XML_SERIES[document.label]
    except KeyError as exc:
        raise ValueError(f"unknown Bank of England XML label {document.label!r}") from exc
    # The export declares no document type. Refusing one also refuses any
    # entity declaration, so no expansion or external fetch can occur.
    if b"<!DOCTYPE" in document.payload.upper() or b"<!ENTITY" in document.payload.upper():
        raise ValueError("Bank of England XML declares a document type")
    root = ElementTree.fromstring(document.payload)
    cubes = [element for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "Cube"]
    series = [element for element in cubes if element.get("SCODE") is not None]
    if (len(series) != 1 or series[0].get("SCODE") != code
            or description not in (series[0].get("DESC") or "")):
        raise ValueError("Bank of England XML series identity changed")
    points: list[ParsedPoint] = []
    seen: set[date] = set()
    for element in series[0].iter():
        if element.tag.rsplit("}", 1)[-1] != "Cube" or element.get("TIME") is None:
            continue
        event_day = _date(element.get("TIME") or "", "%Y-%m-%d")
        # The Database help: a value suppressed for confidentiality reads
        # OBS_VALUE=".." with OBS_CONF="Y"; published values carry "N".
        # A suppressed value stays withheld: a gap, never a zero or a fault.
        if element.get("OBS_CONF") == "Y":
            if (element.get("OBS_VALUE") or element.get("PROV_VALUE") or "..").strip() != "..":
                raise ValueError("Bank of England XML confidentiality flag conflicts with its value")
            continue
        if element.get("OBS_CONF") != "N":
            raise ValueError("Bank of England XML observation has an unknown confidentiality flag")
        # With VPD=Y a provisional observation arrives as PROV_VALUE.
        provisional = element.get("OBS_VALUE") is None and element.get("PROV_VALUE") is not None
        value = _number(element.get("PROV_VALUE" if provisional else "OBS_VALUE") or "")
        updated = _date_time(element.get("LAST_UPDATED") or "")
        if event_day is None or value is None or updated is None:
            raise ValueError("Bank of England XML observation is incomplete")
        if event_day in seen:
            raise ValueError("Bank of England XML observation date is duplicated")
        seen.add(event_day)
        published = updated.replace(tzinfo=ZoneInfo("Europe/London"))
        evidence = {"series": code, "date": event_day.isoformat(), "value": str(value)}
        if provisional:
            # A later final value is then recorded as a revision, not hidden.
            evidence["status"] = "provisional"
        points.append(
            ParsedPoint(
                document.label,
                event_day,
                value,
                json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8"),
                source_publication_time=published,
                quality=QualityState.PROVISIONAL if provisional else QualityState.ESTIMATED,
            )
        )
    # An empty request window is not a fault; Bank Rate rides in the same capture.
    return tuple(points)


def _date_time(value: str) -> datetime | None:
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def parse_boj_csv(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    text = document.payload.decode("utf-8-sig")
    lines = text.splitlines()
    code_row: list[str] | None = None
    update_day: date | None = None
    points: list[ParsedPoint] = []
    for raw_line in lines:
        row = next(csv.reader([raw_line]))
        if row and row[0] == "Series code":
            code_row = row[1:]
            continue
        if row and row[0] == "Last update":
            update_day = _date(row[1] if len(row) > 1 else "", "%Y/%m/%d")
            continue
        if not row:
            continue
        daily = _date(row[0], "%Y/%m/%d")
        monthly = None
        if daily is None and re.fullmatch(r"\d{4}/\d{2}", row[0].strip()):
            year, month = map(int, row[0].split("/"))
            monthly = date(year, month, civil_calendar.monthrange(year, month)[1])
        event_day = daily or monthly
        if event_day is None:
            continue
        if document.label == "JP.BOJ.CURRENT_ACCOUNTS":
            if not code_row:
                raise ValueError("BOJ monthly CSV has no series-code row")
            try:
                column = code_row.index("MD01'MABS1AN113") + 1
            except ValueError as exc:
                raise ValueError("BOJ current-account series column is absent") from exc
        else:
            column = 1
        if len(row) <= column:
            continue
        value = _number(row[column])
        if value is None:
            continue
        publication = None
        # Only the month just before the file's "Last update" takes that date
        # as its release date; month arithmetic keeps December -> January.
        if (
            monthly is not None
            and update_day is not None
            and (update_day.year * 12 + update_day.month)
            - (event_day.year * 12 + event_day.month) == 1
        ):
            publication = datetime.combine(
                update_day,
                datetime.min.time(),
                tzinfo=ZoneInfo("Asia/Tokyo"),
            )
        points.append(
            ParsedPoint(
                document.label,
                event_day,
                value,
                raw_line.encode("utf-8"),
                source_publication_time=publication,
            )
        )
    if not points:
        raise ValueError("BOJ CSV contains no numeric observations")
    return tuple(points)


def _bok_ecos_payload_contains_credential(value: Any, credential: str) -> bool:
    if isinstance(value, str):
        return credential in value
    if isinstance(value, dict):
        return any(
            _bok_ecos_payload_contains_credential(key, credential)
            or _bok_ecos_payload_contains_credential(item, credential)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(
            _bok_ecos_payload_contains_credential(item, credential) for item in value
        )
    return False


def _bok_ecos_search_payload(
    payload: bytes,
    *,
    reject_credential: str | None = None,
) -> tuple[dict[str, Any], list[Any]]:
    try:
        decoded = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("BOK ECOS response is not valid JSON") from exc
    if not isinstance(decoded, dict):
        raise ValueError("BOK ECOS response is not a JSON object")
    if reject_credential and _bok_ecos_payload_contains_credential(
        decoded, reject_credential
    ):
        raise ValueError("BOK ECOS response echoed the API credential")
    result = decoded.get("RESULT")
    if isinstance(result, dict):
        code = str(result.get("CODE") or "unknown")
        message = str(result.get("MESSAGE") or "unspecified source error")
        raise ValueError(f"BOK ECOS returned {code}: {message}")
    search = decoded.get("StatisticSearch")
    if not isinstance(search, dict):
        raise ValueError("BOK ECOS response has no StatisticSearch object")
    rows = search.get("row")
    if not isinstance(rows, list):
        raise ValueError("BOK ECOS response has no row list")
    return search, rows


def parse_bok_ecos(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    """Parse only the two BOK-produced daily series declared by the KR pack."""

    try:
        expected_stat, expected_item = _BOK_ECOS_SERIES[document.label]
    except KeyError as exc:
        raise ValueError(f"unknown BOK ECOS document label {document.label!r}") from exc
    _, rows = _bok_ecos_search_payload(document.payload)
    points: list[ParsedPoint] = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("BOK ECOS row is not an object")
        if row.get("STAT_CODE") != expected_stat:
            raise ValueError(f"BOK ECOS row changed STAT_CODE for {document.label!r}")
        if row.get("ITEM_CODE1") != expected_item:
            raise ValueError(f"BOK ECOS row changed ITEM_CODE1 for {document.label!r}")
        if row.get("UNIT_NAME") != "Percent Per Annum":
            raise ValueError(f"BOK ECOS row changed UNIT_NAME for {document.label!r}")
        raw_time = str(row.get("TIME") or "").strip()
        event_day = (
            _date(raw_time, "%Y%m%d") if re.fullmatch(r"\d{8}", raw_time) else None
        )
        value = _number(row.get("DATA_VALUE"))
        if event_day is None or value is None:
            raise ValueError(f"BOK ECOS row is malformed for {document.label!r}")
        points.append(
            ParsedPoint(
                document.label,
                event_day,
                value,
                _row_evidence(document.label, row),
            )
        )
    if not points:
        raise ValueError("BOK ECOS response contains no numeric observations")
    return tuple(points)


def _cfets_rights_generation(document: FetchedDocument) -> str | None:
    fragment = urllib.parse.urlsplit(document.source_uri).fragment
    if not fragment:
        return None
    try:
        values = urllib.parse.parse_qs(
            fragment,
            keep_blank_values=True,
            strict_parsing=True,
        )
    except ValueError as exc:
        raise ValueError("CFETS document has invalid local rights lineage") from exc
    generations = values.get(_CFETS_RIGHTS_GENERATION_KEY)
    if set(values) != {_CFETS_RIGHTS_GENERATION_KEY} or generations is None:
        raise ValueError("CFETS document has unknown local rights lineage")
    if len(generations) != 1 or not re.fullmatch(
        r"cfets-approval-v2-[0-9a-f]{16}", generations[0]
    ):
        raise ValueError("CFETS document has invalid local rights generation")
    return generations[0]


def _cfets_revision_id(
    document: FetchedDocument,
    event_day: date,
    row_evidence: bytes,
) -> str | None:
    generation = _cfets_rights_generation(document)
    if generation is None:
        return None
    row_hash = hashlib.sha256(row_evidence).hexdigest()[:16]
    return f"cfets:{generation}:{event_day.isoformat()}:{row_hash}"


def _cfets_document_uri(uri: object, approval: _CFETSApproval) -> str:
    parts = urllib.parse.urlsplit(str(uri))
    if parts.fragment:
        raise ValueError("CFETS response URI unexpectedly contained a fragment")
    fragment = urllib.parse.urlencode(
        {_CFETS_RIGHTS_GENERATION_KEY: approval.rights_generation}
    )
    return urllib.parse.urlunsplit((*parts[:4], fragment))


def _cfets_retained_projection(
    *,
    upstream_product: str,
    canonical_output: str,
    records: list[dict[str, str]],
) -> bytes:
    """Encode only the fields the approval permits Seiche to retain."""

    return json.dumps(
        {
            "schema": _CFETS_RETAINED_PROJECTION_SCHEMA,
            "upstream_product": upstream_product,
            "canonical_output": canonical_output,
            "columns": list(_CFETS_RETAINED_PROJECTION_COLUMNS),
            "raw_response_retained": False,
            "records": records,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _cfets_event_date(value: object) -> date | None:
    """Accept the exact date grammar declared by the retained projection."""

    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def _validate_cfets_fdr_schema(payload: bytes) -> None:
    """Bind the headerless chart file to CFETS' separately named schema."""

    try:
        schema = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("CFETS FDR schema response is not valid JSON") from exc
    if not isinstance(schema, dict):
        raise ValueError("CFETS FDR schema response is not an object")
    if schema.get("columns") != list(_CFETS_FDR_CHART_COLUMNS):
        raise ValueError("CFETS FDR chart columns changed")
    graphs = schema.get("graphs")
    if not isinstance(graphs, list) or tuple(
        graph.get("gid") if isinstance(graph, dict) else None for graph in graphs
    ) != _CFETS_FDR_GRAPH_IDS:
        raise ValueError("CFETS FDR graph identities changed")


def _minimize_cfets_fdr007_payload(
    schema_payload: bytes,
    csv_payload: bytes,
    *,
    start: date,
    end: date,
) -> bytes:
    """Validate FDR007 by name and discard every unapproved response field."""

    _validate_cfets_fdr_schema(schema_payload)
    selected_index = _CFETS_FDR_CHART_COLUMNS.index("FDR007")
    records: list[dict[str, str]] = []
    seen_dates: set[date] = set()
    try:
        text = csv_payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CFETS FDR chart is not UTF-8") from exc
    for row in csv.reader(io.StringIO(text)):
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) != len(_CFETS_FDR_CHART_COLUMNS):
            raise ValueError("CFETS FDR chart row does not match named columns")
        event_day = _cfets_event_date(row[0])
        if event_day is None:
            raise ValueError("CFETS FDR007 row has an invalid event date")
        if event_day < start or event_day > end:
            continue
        value = _number(row[selected_index])
        if value is None:
            raise ValueError("CFETS FDR007 row is malformed")
        if event_day in seen_dates:
            raise ValueError("CFETS FDR007 response contains duplicate dates")
        seen_dates.add(event_day)
        records.append(
            {"event_date": event_day.isoformat(), "value": str(value)}
        )
    if not records:
        raise ValueError("CFETS FDR007 response contains no observations")
    return _cfets_retained_projection(
        upstream_product="FDR007",
        canonical_output="CN.CFETS.FDR007",
        records=records,
    )


def _minimize_cfets_shibor_on_payload(
    payload: bytes,
    *,
    start: date,
    end: date,
) -> bytes:
    """Validate named SHIBOR fields and retain only date plus overnight rate."""

    try:
        decoded = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("CFETS SHIBOR response is not valid JSON") from exc
    records = decoded.get("records") if isinstance(decoded, dict) else None
    if not isinstance(records, list):
        raise ValueError("CFETS SHIBOR response has no records list")
    selected: list[dict[str, str]] = []
    seen_dates: set[date] = set()
    for row in records:
        if not isinstance(row, dict) or "showDateCN" not in row or "ON" not in row:
            raise ValueError("CFETS SHIBOR row changed named fields")
        event_day = _cfets_event_date(row["showDateCN"])
        value = _number(row["ON"])
        if event_day is None or value is None:
            raise ValueError("CFETS SHIBOR overnight row is malformed")
        if event_day in seen_dates:
            raise ValueError("CFETS SHIBOR response contains duplicate dates")
        seen_dates.add(event_day)
        if event_day < start or event_day > end:
            raise ValueError("CFETS SHIBOR row falls outside the approved query window")
        selected.append(
            {"event_date": event_day.isoformat(), "value": str(value)}
        )
    if not selected:
        raise ValueError("CFETS SHIBOR response contains no overnight values")
    return _cfets_retained_projection(
        upstream_product="SHIBOR_ON",
        canonical_output="CN.CFETS.SHIBOR_ON",
        records=selected,
    )


def parse_cfets_rates(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    """Parse the selected-field retention envelope, never an upstream body."""

    try:
        payload = json.loads(document.payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("CFETS retained projection is not valid JSON") from exc
    expected_product = {
        "CN.CFETS.FDR007": "FDR007",
        "CN.CFETS.SHIBOR_ON": "SHIBOR_ON",
    }.get(document.label)
    if expected_product is None:
        raise ValueError(f"unknown CFETS retained projection {document.label!r}")
    if not isinstance(payload, dict) or set(payload) != {
        "schema",
        "upstream_product",
        "canonical_output",
        "columns",
        "raw_response_retained",
        "records",
    }:
        raise ValueError("CFETS retained projection has an invalid schema")
    if (
        payload["schema"] != _CFETS_RETAINED_PROJECTION_SCHEMA
        or payload["upstream_product"] != expected_product
        or payload["canonical_output"] != document.label
        or payload["columns"] != list(_CFETS_RETAINED_PROJECTION_COLUMNS)
        or payload["raw_response_retained"] is not False
        or not isinstance(payload["records"], list)
    ):
        raise ValueError("CFETS retained projection changed its approved scope")
    points: list[ParsedPoint] = []
    seen_dates: set[date] = set()
    for row in payload["records"]:
        if not isinstance(row, dict) or set(row) != set(
            _CFETS_RETAINED_PROJECTION_COLUMNS
        ):
            raise ValueError("CFETS retained row has an invalid schema")
        if not all(isinstance(row[field], str) for field in row):
            raise ValueError("CFETS retained row fields must be strings")
        event_day = _cfets_event_date(row["event_date"])
        value = _number(row["value"])
        if event_day is None or value is None or event_day in seen_dates:
            raise ValueError("CFETS retained row is malformed or duplicated")
        seen_dates.add(event_day)
        row_evidence = _row_evidence(expected_product, row)
        points.append(
            ParsedPoint(
                document.label,
                event_day,
                value,
                row_evidence,
                revision_id=_cfets_revision_id(
                    document,
                    event_day,
                    row_evidence,
                ),
            )
        )
    if not points:
        raise ValueError("CFETS retained projection contains no observations")
    return tuple(points)


_NYFED_DISTRIBUTION_FIELDS = {
    # The benchmark is the transaction-volume-weighted median, not P25.
    "percentRate": "MEDIAN",
    "percentPercentile1": "P01",
    "percentPercentile25": "P25",
    "percentPercentile75": "P75",
    "percentPercentile99": "P99",
    "volumeInBillions": "VOLUME",
}


def parse_nyfed_rates(
    document: FetchedDocument,
    *,
    publication_time_policy: PublicationTimePolicy = PublicationTimePolicy.INFER,
) -> tuple[ParsedPoint, ...]:
    publication_time_policy = PublicationTimePolicy(publication_time_policy)
    payload = json.loads(document.payload)
    rows = payload.get("refRates")
    if not isinstance(rows, list):
        raise ValueError("NY Fed response has no refRates list")
    sofrai_mapping = {
        "average30day": "US.NYFED.SOFR_AVERAGE_30D",
        "average90day": "US.NYFED.SOFR_AVERAGE_90D",
        "average180day": "US.NYFED.SOFR_AVERAGE_180D",
        "index": "US.NYFED.SOFR_INDEX",
    }
    points: list[ParsedPoint] = []
    seen: set[tuple[str, date, str]] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        rate_type = str(row.get("type") or "").strip().upper()
        event_day = _date(row.get("effectiveDate"), "%Y-%m-%d")
        if event_day is None:
            continue
        revision = str(row.get("revisionIndicator") or "").strip()
        revision_token = re.sub(
            r"[^A-Za-z0-9._-]+", "-", revision or "unrevised"
        ).strip("-")
        if rate_type in {"SOFR", "TGCR", "BGCR"}:
            mapping = {
                field: f"US.NYFED.{rate_type}_{suffix}"
                for field, suffix in _NYFED_DISTRIBUTION_FIELDS.items()
            }
            publication_time = None
            # Keep existing SOFR evidence/revision identities stable when
            # exposing additional fields from the same captured source row.
            lineage_prefix = "nyfed" if rate_type == "SOFR" else f"nyfed:{rate_type}"
        elif rate_type == "SOFRAI":
            mapping = sofrai_mapping
            # SOFR itself is labelled with the prior business day's effective
            # date, while the Averages and Index are labelled with their same-
            # day value date. They are published shortly after 08:00 ET on
            # that value date, so the adapter's T+1 SOFR clock cannot be used.
            publication_time = (
                None
                if publication_time_policy is PublicationTimePolicy.UNKNOWN
                else datetime.combine(
                    event_day,
                    time(8, 0),
                    tzinfo=ZoneInfo("America/New_York"),
                ).astimezone(UTC)
            )
            lineage_prefix = "nyfed:SOFRAI"
        else:
            continue
        for field, instrument in mapping.items():
            value = _number(row.get(field))
            if value is None:
                # Missing is unknown: never copy another horizon or emit zero.
                continue
            identity = (rate_type, event_day, field)
            if identity in seen:
                raise ValueError(
                    f"NY Fed response contains duplicate {rate_type} "
                    f"{field} for {event_day.isoformat()}"
                )
            seen.add(identity)
            evidence_label = (
                field if rate_type in {"SOFR", "SOFRAI"} else f"{rate_type}.{field}"
            )
            row_evidence = _row_evidence(evidence_label, row)
            content_token = hashlib.sha256(row_evidence).hexdigest()[:16]
            points.append(
                ParsedPoint(
                    instrument,
                    event_day,
                    value,
                    row_evidence,
                    source_publication_time=publication_time,
                    publication_time_policy=publication_time_policy,
                    # Bind the semantic source field and event explicitly even
                    # when upstream supplies no revision indicator. This keeps
                    # the median, tail, averaging horizons, and index distinct
                    # while retaining earlier values as ordinary revisions in
                    # the append-only canonical store.
                    revision_id=(
                        f"{lineage_prefix}:{field}:{event_day.isoformat()}:"
                        f"{revision_token or 'unrevised'}-{content_token}"
                    ),
                )
            )
    if not points:
        raise ValueError(
            "NY Fed response contains no secured distribution or averages/index rows"
        )
    return tuple(
        sorted(
            points,
            key=lambda point: (point.event_time, point.instrument_id),
        )
    )


def parse_nyfed_unsecured_rates(
    document: FetchedDocument,
    *,
    publication_time_policy: PublicationTimePolicy = PublicationTimePolicy.INFER,
) -> tuple[ParsedPoint, ...]:
    """Parse modern volume-weighted medians; pre-2016 EFFR was a mean."""

    publication_time_policy = PublicationTimePolicy(publication_time_policy)
    payload = json.loads(document.payload)
    rows = payload.get("refRates")
    if not isinstance(rows, list):
        raise ValueError("NY Fed unsecured response has no refRates list")
    mappings = {
        rate_type: {
            field: f"US.NYFED.{rate_type}_{suffix}"
            for field, suffix in _NYFED_DISTRIBUTION_FIELDS.items()
        }
        for rate_type in ("EFFR", "OBFR")
    }
    points: list[ParsedPoint] = []
    seen: set[tuple[str, date, str]] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        rate_type = str(row.get("type") or "").strip().upper()
        mapping = mappings.get(rate_type)
        if mapping is None:
            continue
        event_day = _date(row.get("effectiveDate"), "%Y-%m-%d")
        if event_day is None or event_day < date(2016, 3, 1):
            # EFFR changed from a mean to a median on this date; OBFR began
            # then. Earlier data must use a separately governed instrument.
            continue
        revision = str(row.get("revisionIndicator") or "").strip()
        revision_token = re.sub(
            r"[^A-Za-z0-9._-]+", "-", revision or "unrevised"
        ).strip("-")
        for field, instrument in mapping.items():
            value = _number(row.get(field))
            if value is None:
                # An absent distribution statistic is unknown, never zero and
                # never copied from another percentile.
                continue
            identity = (rate_type, event_day, field)
            if identity in seen:
                raise ValueError(
                    "NY Fed unsecured response contains duplicate "
                    f"{rate_type} {field} for {event_day.isoformat()}"
                )
            seen.add(identity)
            row_evidence = _row_evidence(f"{rate_type}.{field}", row)
            content_token = hashlib.sha256(row_evidence).hexdigest()[:16]
            points.append(
                ParsedPoint(
                    instrument,
                    event_day,
                    value,
                    row_evidence,
                    publication_time_policy=publication_time_policy,
                    revision_id=(
                        f"nyfed:{rate_type}:{field}:{event_day.isoformat()}:"
                        f"{revision_token or 'unrevised'}-{content_token}"
                    ),
                )
            )
    if not points:
        raise ValueError(
            "NY Fed unsecured response contains no canonical EFFR or OBFR "
            "distribution rows"
        )
    return tuple(
        sorted(
            points,
            key=lambda point: (point.event_time, point.instrument_id),
        )
    )


# The FOMC's federal funds target range, as the NY Fed reports it on every EFFR
# row (``targetRateFrom`` and ``targetRateTo``). Context only: no capability
# reads these roles and neither bound becomes the policy anchor. FRED's
# DFEDTARL and DFEDTARU copies stay metadata-only.
NYFED_TARGET_RANGE_INSTRUMENTS = (
    ("targetRateFrom", "US.NYFED.FFR_TARGET_RANGE_LOWER"),
    ("targetRateTo", "US.NYFED.FFR_TARGET_RANGE_UPPER"),
)
_MAX_TARGET_RANGE_WIDTH = Decimal("1")


def parse_nyfed_target_range(
    document: FetchedDocument,
    *,
    publication_time_policy: PublicationTimePolicy = PublicationTimePolicy.INFER,
) -> tuple[ParsedPoint, ...]:
    """The federal funds target range bounds reported on the NY Fed's EFFR rows.

    A row without either bound carries no range and is skipped. One bound
    alone, an inverted range or one wider than 100 bp fails the run closed.
    Evidence keeps only the date, the type and the bound, so a revision of the
    rate or its volume on the same row is not a revision of the range. The
    signed NY Fed history archive never calls this parser, so its fixed
    instrument set is unchanged.
    """

    publication_time_policy = PublicationTimePolicy(publication_time_policy)
    payload = json.loads(document.payload)
    rows = payload.get("refRates")
    if not isinstance(rows, list):
        raise ValueError("NY Fed unsecured response has no refRates list")
    points: list[ParsedPoint] = []
    seen: set[date] = set()
    for row in rows:
        if not isinstance(row, dict) or str(row.get("type") or "").strip().upper() != "EFFR":
            continue
        event_day = _date(row.get("effectiveDate"), "%Y-%m-%d")
        if event_day is None:
            continue
        lower, upper = (_number(row.get(field)) for field, _ in NYFED_TARGET_RANGE_INSTRUMENTS)
        if lower is None and upper is None:
            continue
        if (
            lower is None
            or upper is None
            or not Decimal(0) <= upper - lower <= _MAX_TARGET_RANGE_WIDTH
        ):
            raise ValueError(
                f"NY Fed EFFR target range for {event_day.isoformat()} is "
                "incomplete, inverted or wider than 100 bp"
            )
        if event_day in seen:
            raise ValueError(
                "NY Fed unsecured response repeats the EFFR target range for "
                f"{event_day.isoformat()}"
            )
        seen.add(event_day)
        for (field, instrument), value in zip(NYFED_TARGET_RANGE_INSTRUMENTS, (lower, upper)):
            row_evidence = _row_evidence(
                f"EFFR.{field}",
                {"effectiveDate": row.get("effectiveDate"), "type": "EFFR", field: row.get(field)},
            )
            points.append(
                ParsedPoint(
                    instrument,
                    event_day,
                    value,
                    row_evidence,
                    publication_time_policy=publication_time_policy,
                    revision_id=(
                        f"nyfed:EFFR:{field}:{event_day.isoformat()}:"
                        f"{hashlib.sha256(row_evidence).hexdigest()[:16]}"
                    ),
                )
            )
    return tuple(sorted(points, key=lambda point: (point.event_time, point.instrument_id)))


# The Standing Repo Facility rate each overnight repo operation method states:
# a fixed offering rate under full allotment (from 2025-12-11) and a minimum
# bid rate in the earlier multiple-price auctions. The FOMC established the
# SRF on 2021-07-28; earlier overnight repos were temporary operations.
_SRF_RATE_FIELDS = {"Full Allotment": "percentOfferingRate", "Multiple Price": "minimumBidRate"}
_SRF_FIRST_OPERATION = date(2021, 7, 29)
_MAX_SRF_RATE = Decimal("50")


def _parse_nyfed_srf_rate(operations: list[Any]) -> list[ParsedPoint]:
    """One SRF rate per operation date, from every overnight repo operation.

    A date is published only when every overnight repo operation on it states a
    rate in its method's field and all of them agree; otherwise the date is
    withheld, never inferred. Term operations are not the SRF.
    """

    grouped: dict[date, list[dict[str, Any]]] = {}
    for operation in operations:
        if (
            not isinstance(operation, dict)
            or str(operation.get("operationType") or "").strip() != "Repo"
            or str(operation.get("term") or "").strip() != "Overnight"
        ):
            continue
        event_day = _date(operation.get("operationDate"), "%Y-%m-%d")
        if event_day is None or event_day < _SRF_FIRST_OPERATION:
            continue
        grouped.setdefault(event_day, []).append(operation)
    points = []
    for event_day, rows in sorted(grouped.items()):
        rates: set[Decimal] = set()
        stated = []
        complete = True
        for operation in sorted(rows, key=lambda item: str(item.get("operationId") or "")):
            field = _SRF_RATE_FIELDS.get(str(operation.get("operationMethod") or "").strip())
            details = operation.get("details")
            if field is None or not isinstance(details, list) or not details:
                complete = False
                break
            values = [
                _number(detail.get(field)) if isinstance(detail, dict) else None
                for detail in details
            ]
            if any(value is None for value in values):
                complete = False
                break
            rates.update(values)  # type: ignore[arg-type]
            stated.append({
                "operationId": operation.get("operationId"),
                "operationMethod": operation.get("operationMethod"),
                "field": field,
                "rates": [detail.get(field) for detail in details],
            })
        if not complete or len(rates) != 1:
            continue
        (rate,) = rates
        if not Decimal(0) <= rate < _MAX_SRF_RATE:
            raise ValueError(f"NY Fed SRF rate for {event_day.isoformat()} is out of bounds")
        points.append(
            ParsedPoint(
                "US.NYFED.SRF_RATE",
                event_day,
                rate,
                _row_evidence("repo.overnight.srf_rate", {"operationDate": event_day.isoformat(),
                                                          "operations": stated}),
            )
        )
    return points


NYFED_REPO_RESULTS_URI = "https://markets.newyorkfed.org/api/rp/repo/all/results/last/{count}.json"
NYFED_REVERSE_REPO_RESULTS_URI = (
    "https://markets.newyorkfed.org/api/rp/reverserepo/all/results/last/{count}.json"
)
_NYFED_REVERSE_REPO_PATH = "/api/rp/reverserepo/"


def _parse_nyfed_overnight_reverse_repo(
    operations: list[Any],
) -> tuple[ParsedPoint, ...]:
    """ON RRP take-up: accepted overnight reverse repos per operation date.

    The reverse-repo endpoint uses the same ``repo.operations`` envelope as
    the repo endpoint, so the operation type is checked rather than assumed.
    All overnight reverse repos settled on a date are summed, including the
    occasional small value exercise, which matches the published daily total
    of overnight reverse repurchase agreements. A term operation is not ON RRP
    and is never folded in. Missing is not zero: a date with any unreported
    accepted amount is withheld, while an explicit zero is a valid no-take-up
    observation because the official result reported it.
    """

    grouped: dict[date, list[dict[str, Any]]] = {}
    for operation in operations:
        if not isinstance(operation, dict):
            continue
        if (
            str(operation.get("operationType") or "").strip() != "Reverse Repo"
            or str(operation.get("term") or "").strip() != "Overnight"
        ):
            continue
        event_day = _date(operation.get("operationDate"), "%Y-%m-%d")
        if event_day is None:
            continue
        grouped.setdefault(event_day, []).append(operation)
    points = []
    for event_day, rows in sorted(grouped.items()):
        amounts = [_number(row.get("totalAmtAccepted")) for row in rows]
        if any(value is None or value < 0 for value in amounts):
            continue
        # API amounts are dollars; pack normalization expects USD billions.
        value = sum(amounts, Decimal(0)) / Decimal(1_000_000_000)  # type: ignore[arg-type]
        points.append(
            ParsedPoint(
                "US.NYFED.ON_RRP_TAKEUP",
                event_day,
                value,
                _row_evidence("reverseRepo.totalAmtAccepted", rows),
            )
        )
    if not points:
        raise ValueError(
            "NY Fed reverse repo response contains no explicit overnight results"
        )
    return tuple(points)


def parse_nyfed_facilities(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    payload = json.loads(document.payload)
    operations = (payload.get("repo") or {}).get("operations")
    if not isinstance(operations, list):
        raise ValueError("NY Fed response has no repo operations")
    if urllib.parse.urlsplit(document.source_uri).path.startswith(
        _NYFED_REVERSE_REPO_PATH
    ):
        return _parse_nyfed_overnight_reverse_repo(operations)
    grouped: dict[date, list[dict[str, Any]]] = {}
    for operation in operations:
        if not isinstance(operation, dict):
            continue
        event_day = _date(operation.get("operationDate"), "%Y-%m-%d")
        # Missing is not zero. Explicit numeric zero remains a valid no-takeup
        # observation because the official result reported it.
        if event_day is None or operation.get("totalAmtAccepted") is None:
            continue
        grouped.setdefault(event_day, []).append(operation)
    points = []
    for event_day, rows in grouped.items():
        amounts = [_number(row["totalAmtAccepted"]) for row in rows]
        if any(value is None for value in amounts):
            continue
        # API amounts are dollars; pack normalization expects USD billions.
        value = sum(amounts, Decimal(0)) / Decimal(1_000_000_000)  # type: ignore[arg-type]
        points.append(
            ParsedPoint(
                "US.NYFED.SRF_TAKEUP",
                event_day,
                value,
                _row_evidence("totalAmtAccepted", rows),
            )
        )
    points.extend(_parse_nyfed_srf_rate(operations))
    if not points:
        raise ValueError("NY Fed response contains no explicit facility results")
    return tuple(points)


def parse_fiscal_tga(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    payload = json.loads(document.payload)
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise ValueError("FiscalData response has no data list")
    priority = {
        "Treasury General Account (TGA) Opening Balance": 0,
        "Treasury General Account (TGA)": 1,
        "Federal Reserve Account": 2,
    }
    selected: dict[date, tuple[int, dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        event_day = _date(row.get("record_date"), "%Y-%m-%d")
        value = _number(row.get("open_today_bal"))
        account = str(row.get("account_type") or "")
        if event_day is None or value is None or account not in priority:
            continue
        candidate = (priority[account], row)
        if event_day not in selected or candidate[0] < selected[event_day][0]:
            selected[event_day] = candidate
    points = []
    for event_day, (_, row) in sorted(selected.items()):
        # FiscalData reports USD millions; pack source unit is USD billions.
        value = _number(row["open_today_bal"])
        points.append(
            ParsedPoint(
                "US.TREASURY.GOVERNMENT_CASH",
                event_day,
                value / Decimal(1000),  # type: ignore[operator]
                _row_evidence("tga", row),
            )
        )
    if not points:
        raise ValueError("FiscalData response contains no TGA rows")
    return tuple(points)


def _workbook(document: FetchedDocument):
    try:
        import openpyxl
    except ImportError as exc:  # pragma: no cover - deployment extra
        raise RuntimeError(
            "official workbook adapter needs seiche[collectors]"
        ) from exc
    return openpyxl.load_workbook(
        io.BytesIO(document.payload),
        read_only=True,
        data_only=True,
    )


def _workbook_series_rows(document: FetchedDocument) -> tuple[list[str], list[tuple]]:
    workbook = _workbook(document)
    worksheet = (
        workbook["Data"] if "Data" in workbook.sheetnames else workbook.worksheets[0]
    )
    series_ids: list[str] | None = None
    rows: list[tuple] = []
    for values in worksheet.iter_rows(values_only=True):
        row = tuple(values)
        if row and str(row[0]).strip().lower() == "series id":
            series_ids = [
                str(value).strip() if value is not None else "" for value in row
            ]
            continue
        if series_ids is not None and row and isinstance(row[0], (date, datetime)):
            rows.append(row)
    if series_ids is None or not rows:
        raise ValueError("official workbook has no Series ID/data rows")
    return series_ids, rows


def parse_rba_workbook(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    series_ids, rows = _workbook_series_rows(document)
    mappings = {
        "rba_cash": {"FIRMMCRID": "AU.RBA.AONIA"},
        "rba_policy_daily": {"FIRMMCRTD": "AU.RBA.CASH_TARGET"},
        "rba_policy_changes": {
            "ARBAMPNRPESB": "AU.RBA.ES_FLOOR",
            "ARBAMPNORR": "AU.RBA.STANDING_CEILING",
        },
    }
    try:
        selected = mappings[document.label]
    except KeyError as exc:
        raise ValueError(f"unknown RBA document label {document.label!r}") from exc
    columns = {
        index: selected[series_id]
        for index, series_id in enumerate(series_ids)
        if series_id in selected
    }
    if not columns:
        raise ValueError("RBA workbook no longer contains expected series IDs")
    points: list[ParsedPoint] = []
    for row in rows:
        event_day = _date(row[0])
        if event_day is None:
            continue
        for column, instrument in columns.items():
            if len(row) <= column:
                continue
            value = _number(row[column])
            if value is None:
                continue
            evidence = _row_evidence(
                series_ids[column],
                [event_day.isoformat(), str(row[column])],
            )
            points.append(ParsedPoint(instrument, event_day, value, evidence))
    if not points:
        raise ValueError("RBA workbook contains no expected numeric observations")
    return tuple(points)


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self.tables: list[list[list[str]]] = []
        self._table: list[list[str]] | None = None
        self._table_depth = 0
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() == "table":
            if self._table_depth == 0:
                self._table = []
            self._table_depth += 1
        elif tag.lower() == "tr":
            self._row = []
        elif tag.lower() in {"td", "th"} and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"td", "th"} and self._cell is not None:
            value = " ".join("".join(self._cell).replace("\xa0", " ").split())
            if self._row is not None:
                self._row.append(value)
            self._cell = None
        elif tag.lower() == "tr" and self._row is not None:
            self.rows.append(self._row)
            if self._table is not None:
                self._table.append(self._row)
            self._row = None
        elif tag.lower() == "table" and self._table_depth:
            self._table_depth -= 1
            if self._table_depth == 0 and self._table is not None:
                self.tables.append(self._table)
                self._table = None


class _HiddenInputParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.values: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs) -> None:
        values = dict(attrs)
        if (
            tag.lower() == "input"
            and values.get("type", "").lower() == "hidden"
            and values.get("name")
        ):
            self.values[values["name"]] = values.get("value", "")


def _table_rows(payload: bytes) -> list[list[str]]:
    parser = _TableParser()
    parser.feed(payload.decode("utf-8-sig", errors="replace"))
    return parser.rows


def _html_tables(payload: bytes) -> list[list[list[str]]]:
    parser = _TableParser()
    parser.feed(payload.decode("utf-8-sig", errors="replace"))
    return parser.tables


def parse_mas_sora(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    year: int | None = None
    month: int | None = None
    points: list[ParsedPoint] = []
    for row in _table_rows(document.payload):
        if len(row) != 6:
            continue
        if row[0].isdigit():
            year = int(row[0])
        if row[1]:
            try:
                month = datetime.strptime(row[1][:3], "%b").month
            except ValueError:
                continue
        if year is None or month is None or not row[2].isdigit():
            continue
        event_day = date(year, month, int(row[2]))
        publication_day = _date(row[3], "%d %b %Y")
        value = _number(row[4])
        if publication_day is None or value is None:
            continue
        publication = datetime.combine(
            publication_day,
            datetime.min.time().replace(hour=9),
            tzinfo=ZoneInfo("Asia/Singapore"),
        )
        points.append(
            ParsedPoint(
                "SG.MAS.SORA",
                event_day,
                value,
                _row_evidence("sora", row),
                source_publication_time=publication,
            )
        )
    if not points:
        raise ValueError("MAS result contains no SORA rows")
    return tuple(points)


def parse_mas_rates(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    year: int | None = None
    month: int | None = None
    points: list[ParsedPoint] = []
    for row in _table_rows(document.payload):
        if len(row) != 5:
            continue
        if row[0].isdigit():
            year = int(row[0])
        if row[1]:
            try:
                month = datetime.strptime(row[1][:3], "%b").month
            except ValueError:
                continue
        if year is None or month is None or not row[2].isdigit():
            continue
        event_day = date(year, month, int(row[2]))
        for column, instrument in (
            (3, "SG.MAS.STANDING_DEPOSIT"),
            (4, "SG.MAS.STANDING_BORROWING"),
        ):
            value = _number(row[column])
            if value is not None:
                points.append(
                    ParsedPoint(
                        instrument,
                        event_day,
                        value,
                        _row_evidence(instrument, row),
                    )
                )
    if not points:
        raise ValueError("MAS result contains no standing-facility rows")
    return tuple(points)


def parse_hkma_json(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    payload = json.loads(document.payload)
    records = (payload.get("result") or {}).get("records")
    if not isinstance(records, list):
        raise ValueError("HKMA response has no records")
    mapping = {
        "disc_win_base_rate": "HK.HKMA.BASE_RATE",
        "closing_balance": "HK.HKMA.AGGREGATE_BALANCE",
    }
    points: list[ParsedPoint] = []
    for row in records:
        if not isinstance(row, dict):
            continue
        event_day = _date(row.get("end_of_date"), "%Y-%m-%d")
        if event_day is None:
            continue
        for field, instrument in mapping.items():
            value = _number(row.get(field))
            if value is None:
                continue
            points.append(
                ParsedPoint(
                    instrument,
                    event_day,
                    value,
                    _row_evidence(field, row),
                )
            )
    if not points:
        raise ValueError("HKMA response contains no mapped rows")
    return tuple(points)


def _html_text(fragment: str) -> str:
    return " ".join(
        html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ").split()
    )


def _html_row_by_id(text: str, row_id: str) -> tuple[list[str], bytes] | None:
    for match in re.finditer(r"<tr\b[^>]*>.*?</tr>", text, re.IGNORECASE | re.DOTALL):
        block = match.group(0)
        if not re.search(rf'id=["\']{re.escape(row_id)}["\']', block, re.IGNORECASE):
            continue
        cells = [
            _html_text(value)
            for value in re.findall(
                r"<(?:td|th)\b[^>]*>(.*?)</(?:td|th)>",
                block,
                re.IGNORECASE | re.DOTALL,
            )
        ]
        return cells, block.encode("utf-8")
    return None


def parse_rbi_html(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    from seiche.sources.rbi import parse_mmo

    # The homepage policy and bill rows have no applicable observation date.
    # Separate dated weekly/policy/sovereign adapters own those series now.
    return () if document.label == "rbi_home" else parse_mmo(document)


_RBNZ_COLUMN_HEADINGS = {
    "NZ.RBNZ.OCR": "official cash rate",
    "NZ.RBNZ.OVERNIGHT_DEPOSIT": "overnight deposit",
    "NZ.RBNZ.OVERNIGHT_REVERSE_REPO": "overnight reverse",
}
_RBNZ_SERIES_IDS = {
    "INM.DP1.N": "NZ.RBNZ.OCR",
    "INM.DD1.N": "NZ.RBNZ.OVERNIGHT_DEPOSIT",
    "INM.DD2.N": "NZ.RBNZ.OVERNIGHT_REVERSE_REPO",
}


def _rbnz_html_data_rows(payload: bytes) -> tuple[list[list[str]], dict[int, str]]:
    """Locate the declared B2 table instead of accepting any dated HTML table."""

    for rows in _html_tables(payload):
        for header_index, row in enumerate(rows):
            normalized = [" ".join(value.lower().split()) for value in row]
            if not normalized or normalized[0] != "date":
                continue
            columns: dict[int, str] = {}
            for column, heading in enumerate(normalized):
                for instrument, needle in _RBNZ_COLUMN_HEADINGS.items():
                    if needle in heading:
                        columns[column] = instrument
            if len(columns) == len(_RBNZ_COLUMN_HEADINGS) and set(
                columns.values()
            ) == set(_RBNZ_COLUMN_HEADINGS):
                return rows[header_index + 1 :], columns
    raise ValueError("RBNZ HTML page has no expected B2 interest-rate table header")


def _validate_rbnz_workbook_archive(payload: bytes) -> None:
    """Bound ZIP expansion before openpyxl reads an upstream workbook."""

    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            members = archive.infolist()
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError("RBNZ workbook is not a valid XLSX ZIP archive") from exc
    if not members or len(members) > _RBNZ_MAX_XLSX_MEMBERS:
        raise ValueError("RBNZ workbook exceeds the XLSX member limit")
    if len({member.filename for member in members}) != len(members):
        raise ValueError("RBNZ workbook contains duplicate XLSX member names")
    expanded_bytes = 0
    for member in members:
        parts = member.filename.replace("\\", "/").split("/")
        if member.filename.startswith("/") or ".." in parts:
            raise ValueError("RBNZ workbook contains an unsafe XLSX member name")
        if member.flag_bits & 0x1:
            raise ValueError("RBNZ workbook contains an encrypted XLSX member")
        if member.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
            raise ValueError("RBNZ workbook uses an unsupported ZIP compression method")
        expanded_bytes += member.file_size
        if expanded_bytes > _RBNZ_MAX_XLSX_EXPANDED_BYTES:
            raise ValueError("RBNZ workbook exceeds the XLSX expansion limit")


def _bounded_rbnz_worksheets(
    document: FetchedDocument,
) -> list[tuple[str, list[tuple]]]:
    _validate_rbnz_workbook_archive(document.payload)
    workbook = _workbook(document)
    try:
        if len(workbook.worksheets) > _RBNZ_MAX_WORKBOOK_SHEETS:
            raise ValueError("RBNZ workbook exceeds the worksheet limit")
        worksheets: list[tuple[str, list[tuple]]] = []
        row_count = 0
        cell_count = 0
        for sheet in workbook.worksheets:
            if (
                sheet.max_column is not None
                and sheet.max_column > _RBNZ_MAX_WORKBOOK_COLUMNS
            ):
                raise ValueError("RBNZ workbook exceeds the column limit")
            if (
                sheet.max_row is not None
                and row_count + sheet.max_row > _RBNZ_MAX_WORKBOOK_ROWS
            ):
                raise ValueError("RBNZ workbook exceeds the row limit")
            rows: list[tuple] = []
            for values in sheet.iter_rows(values_only=True):
                row = tuple(values)
                row_count += 1
                cell_count += len(row)
                if cell_count > _RBNZ_MAX_WORKBOOK_CELLS:
                    raise ValueError("RBNZ workbook exceeds the cell limit")
                if row_count > _RBNZ_MAX_WORKBOOK_ROWS:
                    raise ValueError("RBNZ workbook exceeds the row limit")
                if len(row) > _RBNZ_MAX_WORKBOOK_COLUMNS:
                    raise ValueError("RBNZ workbook exceeds the column limit")
                rows.append(row)
            worksheets.append((sheet.title, rows))
        return worksheets
    finally:
        workbook.close()


def _rbnz_workbook_data_rows(
    document: FetchedDocument,
) -> tuple[list[tuple], dict[int, str]]:
    """Locate one unambiguous B2 worksheet using IDs, then legacy headings."""

    worksheets = _bounded_rbnz_worksheets(document)
    expected = set(_RBNZ_COLUMN_HEADINGS)
    candidates: list[tuple[str, list[tuple], dict[int, str]]] = []
    saw_series_layout = any(
        " ".join(title.lower().split()) in {"series definitions", "table description"}
        for title, _ in worksheets
    )

    for title, rows in worksheets:
        for index, row in enumerate(rows):
            marker = " ".join(str(row[0] or "").lower().split()) if row else ""
            values = {str(value).strip() for value in row}
            if marker.startswith("series id") or values.intersection(_RBNZ_SERIES_IDS):
                saw_series_layout = True
            if marker != "series id":
                continue
            columns = {
                column: _RBNZ_SERIES_IDS[str(value).strip()]
                for column, value in enumerate(row)
                if str(value).strip() in _RBNZ_SERIES_IDS
            }
            if len(columns) != len(expected) or set(columns.values()) != expected:
                continue
            data_rows = [
                tuple(candidate)
                for candidate in rows[index + 1 :]
                if candidate
                and _date(candidate[0]) is not None
                and any(
                    len(candidate) > column and _number(candidate[column]) is not None
                    for column in columns
                )
            ]
            if data_rows:
                candidates.append((title, data_rows, columns))

    # A modern workbook declaring Series IDs must satisfy the exact ID contract;
    # never downgrade it to fuzzy display-heading matching.
    if not saw_series_layout:
        for title, rows in worksheets:
            for index, row in enumerate(rows):
                if not row or str(row[0]).strip().lower() != "date":
                    continue
                if any(
                    any(value is not None and str(value).strip() for value in prior)
                    for prior in rows[:index]
                ):
                    continue
                following = next(
                    (
                        candidate
                        for candidate in rows[index + 1 :]
                        if candidate
                        and any(
                            value is not None and str(value).strip()
                            for value in candidate
                        )
                    ),
                    (),
                )
                if not following or _date(following[0]) is None:
                    continue
                columns: dict[int, str] = {}
                for column, heading in enumerate(row):
                    normalized = " ".join(str(heading or "").lower().split())
                    for instrument, needle in _RBNZ_COLUMN_HEADINGS.items():
                        if needle in normalized:
                            columns[column] = instrument
                if len(columns) != len(expected) or set(columns.values()) != expected:
                    continue
                data_rows = [
                    tuple(candidate)
                    for candidate in rows[index + 1 :]
                    if candidate
                    and _date(candidate[0]) is not None
                    and any(
                        len(candidate) > column
                        and _number(candidate[column]) is not None
                        for column in columns
                    )
                ]
                if data_rows:
                    candidates.append((title, data_rows, columns))

    if len(candidates) != 1:
        titles = ", ".join(title for title, _, _ in candidates) or "none"
        raise ValueError(
            "RBNZ workbook must contain exactly one usable B2 data sheet; "
            f"found {len(candidates)} ({titles})"
        )
    _, rows, columns = candidates[0]
    return rows, columns


def parse_rbnz(document: FetchedDocument) -> tuple[ParsedPoint, ...]:
    points: list[ParsedPoint] = []
    if (
        "spreadsheet" in document.media_type
        or document.source_uri.endswith(".xlsx")
        or document.payload.startswith(b"PK\x03\x04")
    ):
        rows, columns = _rbnz_workbook_data_rows(document)
        for row in rows:
            if not row:
                continue
            event_day = _date(row[0])
            if event_day is None:
                continue
            for column, instrument in columns.items():
                if len(row) <= column or (value := _number(row[column])) is None:
                    continue
                points.append(
                    ParsedPoint(
                        instrument,
                        event_day,
                        value,
                        _row_evidence(instrument, [event_day, row[column]]),
                    )
                )
    else:
        rows, columns = _rbnz_html_data_rows(document.payload)
        for row in rows:
            if not row:
                continue
            event_day = _date(row[0], "%d %b %Y", "%d %B %Y")
            if event_day is None:
                continue
            for column, instrument in columns.items():
                if len(row) <= column:
                    continue
                value = _number(row[column])
                if value is not None:
                    points.append(
                        ParsedPoint(
                            instrument,
                            event_day,
                            value,
                            _row_evidence(
                                instrument,
                                [event_day.isoformat(), str(row[column])],
                            ),
                        )
                    )
    allowed = {
        "rbnz_policy": {"NZ.RBNZ.OCR"},
        "rbnz_wholesale": {
            "NZ.RBNZ.OVERNIGHT_DEPOSIT",
            "NZ.RBNZ.OVERNIGHT_REVERSE_REPO",
        },
    }[document.label]
    selected = tuple(point for point in points if point.instrument_id in allowed)
    if not selected:
        raise ValueError("RBNZ source contains no mapped rows")
    return selected


async def _mas_documents(
    client: httpx.AsyncClient,
    *,
    label: str,
    columns: tuple[int, ...],
    start_year: int,
    end_year: int,
    end_month: int,
) -> tuple[FetchedDocument, ...]:
    uri = "https://eservices.mas.gov.sg/statistics/dir/DomesticInterestRates.aspx"
    response = await client.get(uri)
    response.raise_for_status()
    hidden = _HiddenInputParser()
    hidden.feed(response.text)
    form = {
        **hidden.values,
        "ctl00$ContentPlaceHolder1$StartYearDropDownList": str(start_year),
        "ctl00$ContentPlaceHolder1$EndYearDropDownList": str(end_year),
        "ctl00$ContentPlaceHolder1$StartMonthDropDownList": "1",
        "ctl00$ContentPlaceHolder1$EndMonthDropDownList": str(end_month),
        "ctl00$ContentPlaceHolder1$Button1": "Display",
    }
    for column in columns:
        form[f"ctl00$ContentPlaceHolder1$ColumnsCheckBoxList${column}"] = "on"
    result = await client.post(uri, data=form)
    result.raise_for_status()
    if "ResultsContainerPanel" not in result.text:
        raise ValueError("MAS form returned no result table")
    return (
        FetchedDocument(
            str(result.url),
            "text/html",
            result.content,
            label,
        ),
    )


def _response_media_type(
    response: httpx.Response,
    default: str = "application/octet-stream",
) -> str:
    return response.headers.get("content-type", default).split(";", 1)[0].lower()


async def _fetch_hkma_documents(
    client: httpx.AsyncClient,
) -> tuple[FetchedDocument, ...]:
    """Fetch HKMA liquidity within one transport/5xx retry budget."""

    for attempt in range(len(_HKMA_RETRY_DELAYS_SECONDS) + 1):
        try:
            response = await client.get(
                _HKMA_LIQUIDITY_URI,
                params={"pagesize": 1000},
                headers={"Accept": "application/json", "User-Agent": USER_AGENT},
            )
        except httpx.RequestError:
            if attempt == len(_HKMA_RETRY_DELAYS_SECONDS):
                raise
        else:
            if not 500 <= response.status_code < 600:
                response.raise_for_status()
                return (
                    FetchedDocument(
                        str(response.url),
                        _response_media_type(response),
                        response.content,
                        "hkma_liquidity",
                    ),
                )
            if attempt == len(_HKMA_RETRY_DELAYS_SECONDS):
                response.raise_for_status()
        await _sleep(_HKMA_RETRY_DELAYS_SECONDS[attempt])
    raise RuntimeError(
        "HKMA request loop exhausted without a response"
    )  # pragma: no cover


def _rbnz_failure_detail(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code} from {exc.response.url}"
    if isinstance(exc, httpx.RequestError):
        return f"{type(exc).__name__} from {exc.request.url}: {exc}"
    return f"{type(exc).__name__}: {exc}"


def _rbnz_access_today() -> date:
    return datetime.now(UTC).date()


def _require_rbnz_access_approval() -> None:
    """Require a bounded operator attestation to RBNZ's written permission."""

    approval_hash = os.getenv(_RBNZ_ACCESS_APPROVAL_SHA256_ENV, "").strip().lower()
    valid_until_raw = os.getenv(_RBNZ_ACCESS_APPROVAL_VALID_UNTIL_ENV, "").strip()
    try:
        valid_until = date.fromisoformat(valid_until_raw)
    except ValueError:
        valid_until = None
    if not re.fullmatch(r"[0-9a-f]{64}", approval_hash) or valid_until is None:
        raise RBNZAccessPolicyUnavailableError(
            "RBNZ automated access is disabled before any request: prior written "
            f"permission is required by {_RBNZ_TERMS_URI}; configure an approval "
            "artifact SHA-256 and ISO valid-until date only after approval"
        )
    today = _rbnz_access_today()
    review_days = (valid_until - today).days
    if review_days < 0:
        raise RBNZAccessPolicyUnavailableError(
            "RBNZ automated-access approval review has expired; no request was made"
        )
    if review_days > _RBNZ_MAX_APPROVAL_REVIEW_DAYS:
        raise RBNZAccessPolicyUnavailableError(
            "RBNZ automated-access approval must be reviewed within 366 days; "
            "no request was made"
        )


def _cfets_access_today() -> date:
    return datetime.now(UTC).date()


def _cfets_approval_expected_owner() -> tuple[int, int]:
    try:
        group_id = grp.getgrnam(_CFETS_APPROVAL_GROUP).gr_gid
    except KeyError as exc:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval cannot be validated because the service group is absent; "
            "no request was made"
        ) from exc
    return 0, group_id


def _read_cfets_approval_bytes(path: Path) -> bytes:
    """Open one immutable approval identity without following the final symlink."""

    if not hasattr(os, "O_NOFOLLOW"):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval validation requires no-follow file opens; "
            "no request was made"
        )
    flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact is missing or cannot be opened safely; "
            "no request was made"
        ) from exc
    try:
        metadata = os.fstat(descriptor)
        expected_uid, expected_gid = _cfets_approval_expected_owner()
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != expected_uid
            or metadata.st_gid != expected_gid
            or stat.S_IMODE(metadata.st_mode) != _CFETS_APPROVAL_MODE
            or metadata.st_nlink != 1
        ):
            raise CFETSAccessPolicyUnavailableError(
                "CFETS approval artifact ownership, mode, or file type is unsafe; "
                "no request was made"
            )
        if not 0 < metadata.st_size <= _CFETS_APPROVAL_MAX_BYTES:
            raise CFETSAccessPolicyUnavailableError(
                "CFETS approval artifact size is unsafe; no request was made"
            )
        chunks: list[bytes] = []
        remaining = _CFETS_APPROVAL_MAX_BYTES + 1
        while remaining:
            chunk = os.read(descriptor, min(remaining, 4096))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        payload = b"".join(chunks)
    finally:
        os.close(descriptor)
    if len(payload) != metadata.st_size:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact changed while being read; no request was made"
        )
    return payload


def _hash_cfets_licence_evidence(path: Path) -> str:
    """Hash the fixed operator evidence without following or retaining it.

    The approval file is only a scope declaration.  Its evidence digest is
    meaningful only when it matches an actual root-controlled permission
    artifact, so runtime validates both objects before opening the network.
    """

    if not hasattr(os, "O_NOFOLLOW"):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS licence evidence validation requires no-follow file opens; "
            "no request was made"
        )
    flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS licence evidence is missing or cannot be opened safely; "
            "no request was made"
        ) from exc
    try:
        before = os.fstat(descriptor)
        expected_uid, expected_gid = _cfets_approval_expected_owner()
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != expected_uid
            or before.st_gid != expected_gid
            or stat.S_IMODE(before.st_mode) != _CFETS_APPROVAL_MODE
            or before.st_nlink != 1
        ):
            raise CFETSAccessPolicyUnavailableError(
                "CFETS licence evidence ownership, mode, or file type is unsafe; "
                "no request was made"
            )
        if not 0 < before.st_size <= _CFETS_LICENCE_EVIDENCE_MAX_BYTES:
            raise CFETSAccessPolicyUnavailableError(
                "CFETS licence evidence size is unsafe; no request was made"
            )
        digest = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(descriptor, 64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > _CFETS_LICENCE_EVIDENCE_MAX_BYTES:
                raise CFETSAccessPolicyUnavailableError(
                    "CFETS licence evidence size is unsafe; no request was made"
                )
            digest.update(chunk)
        after = os.fstat(descriptor)
    finally:
        os.close(descriptor)
    identity_before = (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
        before.st_ctime_ns,
    )
    identity_after = (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    )
    if total != before.st_size or identity_before != identity_after:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS licence evidence changed while being read; no request was made"
        )
    return digest.hexdigest()


def _parse_cfets_approval(payload: bytes) -> tuple[dict[str, str], date]:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact is not UTF-8; no request was made"
        ) from exc
    if "\r" in text or not text.endswith("\n"):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact has a non-canonical line format; "
            "no request was made"
        )
    fields: dict[str, str] = {}
    for line in text.splitlines():
        key, separator, value = line.partition("=")
        if (
            separator != "="
            or not re.fullmatch(r"[a-z0-9_]+", key)
            or not value
            or key in fields
        ):
            raise CFETSAccessPolicyUnavailableError(
                "CFETS approval artifact key/value schema is invalid; "
                "no request was made"
            )
        fields[key] = value
    if fields.keys() != _CFETS_APPROVAL_FIELDS:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact has missing or unknown fields; no request was made"
        )
    if any(fields[key] != value for key, value in _CFETS_APPROVAL_FIXED_FIELDS.items()):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact does not grant the exact endpoints, products, "
            "canonical outputs, selected-field retention, research-only, and "
            "nonpublication scope; no request was made"
        )
    if fields["licence_evidence_path"] != str(
        _CFETS_LICENCE_EVIDENCE_CANONICAL_PATH
    ):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact does not name the canonical licence evidence; "
            "no request was made"
        )
    if not re.fullmatch(r"[0-9a-f]{64}", fields["licence_evidence_sha256"]):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact has no valid licence-evidence digest; "
            "no request was made"
        )
    try:
        valid_until = date.fromisoformat(fields["valid_until"])
    except ValueError as exc:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact has no valid ISO expiry; no request was made"
        ) from exc
    if valid_until.isoformat() != fields["valid_until"]:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact expiry is not canonical; no request was made"
        )
    return fields, valid_until


def _require_cfets_access_license(*, today: date | None = None) -> _CFETSApproval:
    """Validate content-bound, scope-bound proof before any CFETS request."""

    configured_path = os.getenv(_CFETS_APPROVAL_PATH_ENV, "").strip()
    expected_hash = os.getenv(_CFETS_APPROVAL_SHA256_ENV, "").strip().lower()
    if configured_path != str(_CFETS_APPROVAL_CANONICAL_PATH) or not re.fullmatch(
        r"[0-9a-f]{64}", expected_hash
    ):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS value collection is disabled before any request: an "
            f"operator-held data licence or written permission is required; see "
            f"{_CFETS_TERMS_URI}. Configure {_CFETS_APPROVAL_PATH_ENV} and "
            f"{_CFETS_APPROVAL_SHA256_ENV} only after approval"
        )
    payload = _read_cfets_approval_bytes(_CFETS_APPROVAL_CANONICAL_PATH)
    actual_hash = hashlib.sha256(payload).hexdigest()
    if not hmac.compare_digest(actual_hash, expected_hash):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval artifact digest does not match the configured proof; "
            "no request was made"
        )
    fields, valid_until = _parse_cfets_approval(payload)
    evidence_hash = _hash_cfets_licence_evidence(
        _CFETS_LICENCE_EVIDENCE_CANONICAL_PATH
    )
    if not hmac.compare_digest(
        evidence_hash,
        fields["licence_evidence_sha256"],
    ):
        raise CFETSAccessPolicyUnavailableError(
            "CFETS licence evidence digest does not match the approval artifact; "
            "no request was made"
        )
    review_days = (valid_until - (today or _cfets_access_today())).days
    if review_days < 0:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS data-licence review has expired; no request was made"
        )
    if review_days > _CFETS_MAX_LICENSE_REVIEW_DAYS:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS data-licence proof must be reviewed within 366 days; "
            "no request was made"
        )
    return _CFETSApproval(actual_hash, valid_until)


def _revalidate_cfets_approval(
    expected: _CFETSApproval,
) -> _CFETSApproval:
    """Require the same live approval generation at an I/O boundary."""

    current = _require_cfets_access_license(today=_cfets_access_today())
    if current.artifact_sha256 != expected.artifact_sha256:
        raise CFETSAccessPolicyUnavailableError(
            "CFETS approval changed during collection; no further request or "
            "retained write was made"
        )
    return current


def _rbnz_request_headers(*, navigation: bool) -> dict[str, str]:
    """Identify Seiche honestly on an operator-approved RBNZ connection."""

    headers = {
        "Accept-Encoding": "identity",
        "Accept-Language": "en-NZ,en;q=0.8",
        "User-Agent": USER_AGENT,
    }
    if navigation:
        headers["Accept"] = "text/html, application/xhtml+xml;q=0.9"
    else:
        headers.update(
            {
                "Accept": f"{_RBNZ_XLSX_MEDIA_TYPE}, application/octet-stream;q=0.9",
                "Referer": _RBNZ_B2_PAGE_URI,
            }
        )
    return headers


def _validate_rbnz_url(url: str) -> None:
    """Accept only the two canonical RBNZ HTTPS hostnames and default port."""

    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"invalid RBNZ response URL: {url!r}") from exc
    host = (parsed.hostname or "").lower().rstrip(".")
    if (
        parsed.scheme != "https"
        or host not in _RBNZ_ALLOWED_HOSTS
        or port not in {None, 443}
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError(f"RBNZ response left its official HTTPS origin: {url}")


async def _read_rbnz_url(
    client: httpx.AsyncClient,
    uri: str,
    headers: dict[str, str],
) -> tuple[str, str, bytes]:
    """Perform one bounded request without following a redirect."""

    _validate_rbnz_url(uri)
    try:
        async with asyncio.timeout(_RBNZ_TOTAL_RESPONSE_TIMEOUT_SECONDS):
            async with client.stream(
                "GET", uri, headers=headers, follow_redirects=False
            ) as response:
                final_uri = str(response.url)
                _validate_rbnz_url(final_uri)
                if response.status_code != 200:
                    response.raise_for_status()
                    raise ValueError(f"HTTP {response.status_code} from {final_uri}")
                content_encoding = (
                    response.headers.get("content-encoding", "").strip().lower()
                )
                if content_encoding not in {"", "identity"}:
                    raise ValueError(
                        "RBNZ response used an unsupported transport content encoding"
                    )
                length = response.headers.get("content-length")
                if length is not None:
                    declared = int(length)
                    if declared < 0 or declared > _RBNZ_MAX_BODY_BYTES:
                        raise ValueError("RBNZ response exceeds the 8 MiB body limit")
                payload = bytearray()
                async for chunk in response.aiter_raw():
                    payload.extend(chunk)
                    if len(payload) > _RBNZ_MAX_BODY_BYTES:
                        raise ValueError("RBNZ response exceeds the 8 MiB body limit")
                return final_uri, _response_media_type(response), bytes(payload)
    except TimeoutError as exc:
        raise ValueError("RBNZ response exceeded the total response deadline") from exc


def _validate_rbnz_document(document: FetchedDocument) -> None:
    """Prove a candidate can emit the adapter's declared B2 instruments."""

    try:
        parse_rbnz(document)
    except Exception as exc:  # noqa: BLE001 - normalize source/parser failures
        raise ValueError(
            f"{document.source_uri} has no usable {document.label} B2 data: "
            f"{type(exc).__name__}: {exc}"
        ) from exc


async def _fetch_rbnz_document(
    client: httpx.AsyncClient,
    label: str,
    *,
    historical_backfill: bool,
) -> tuple[FetchedDocument, ...]:
    """Try the official B2 workbook, then its canonical official HTML table."""

    _require_rbnz_access_approval()
    try:
        source_uri, media_type, payload = await _read_rbnz_url(
            client,
            _RBNZ_B2_XLSX_URI,
            _rbnz_request_headers(navigation=False),
        )
        _validate_rbnz_url(source_uri)
        if not payload.startswith(b"PK\x03\x04"):
            raise ValueError(
                f"{source_uri} returned {media_type} instead of an XLSX workbook"
            )
        document = FetchedDocument(
            source_uri,
            media_type or _RBNZ_XLSX_MEDIA_TYPE,
            payload,
            label,
        )
        _validate_rbnz_document(document)
    except (httpx.HTTPError, ValueError) as exc:
        primary_failure = _rbnz_failure_detail(exc)
    else:
        return (document,)

    try:
        source_uri, media_type, payload = await _read_rbnz_url(
            client,
            _RBNZ_B2_PAGE_URI,
            _rbnz_request_headers(navigation=True),
        )
        _validate_rbnz_url(source_uri)
        document = FetchedDocument(
            source_uri,
            media_type or "text/html",
            payload,
            label,
        )
        _validate_rbnz_document(document)
    except (httpx.HTTPError, ValueError) as exc:
        fallback_failure = _rbnz_failure_detail(exc)
        raise RBNZSourceUnavailableError(
            f"RBNZ B2 workbook failed ({primary_failure}); canonical HTML "
            f"fallback failed ({fallback_failure})"
        ) from exc
    if historical_backfill:
        raise RBNZSourceUnavailableError(
            f"RBNZ B2 workbook failed ({primary_failure}); canonical HTML "
            f"fallback at {document.source_uri} is a recent summary and cannot "
            "satisfy a historical backfill"
        )
    return (document,)


def build_official_adapters(
    *,
    registry: MarketRegistry | None = None,
    repository: MarketRepository | None = None,
    backfill: bool = False,
    clock=None,
) -> tuple[FunctionalCanonicalAdapter, ...]:
    """Construct every deployable official adapter.

    Licensed and tenant connectors are declared by packs but are not invented
    here. SONIA is the one restricted official publication we ingest for
    derived computation; its pack policy prevents raw-value redistribution.
    """

    markets = registry or default_registry()
    now = (clock() if clock is not None else datetime.now(UTC)).astimezone(UTC)
    recent_start = now.date() - timedelta(days=45)
    configured_start = date.fromisoformat(
        os.getenv("SEICHE_CANONICAL_START", "2018-01-01")
    )
    start = configured_start if backfill else recent_start
    adapters: list[FunctionalCanonicalAdapter] = []

    def request_window(*, timezone_name: str = "UTC") -> tuple[date, date]:
        # A worker keeps these adapters across many scheduled runs. Sample the
        # clock once per fetch so rolling bounds advance while pagination stays
        # on one interval. An explicit backfill retains its construction cutoff.
        current = now if backfill else (
            clock() if clock is not None else datetime.now(UTC)
        ).astimezone(UTC)
        end = current.astimezone(ZoneInfo(timezone_name)).date()
        return (configured_start if backfill else end - timedelta(days=45), end)

    def add(
        market_id: str,
        adapter_id: str,
        source: str,
        fetcher,
        parser,
        timeout=60.0,
        availability_check=None,
    ):
        adapters.append(
            FunctionalCanonicalAdapter(
                pack=markets.get(market_id),
                adapter_id=adapter_id,
                source=source,
                fetcher=fetcher,
                parser=parser,
                repository=repository,
                clock=clock,
                timeout_seconds=timeout,
                historical_backfill=backfill,
                availability_check=availability_check,
            )
        )

    from seiche.sources import frb_release_package

    def board_package_adapter(package, declared):
        async def fetch_board_package(client):
            return await frb_release_package.fetch_package(client, package)

        def parse_board_package_window(document):
            start, end = request_window(timezone_name=package.window_timezone)
            if not backfill:
                start = end - timedelta(days=package.routine_window_days)
            # Every pinned series is validated; only declared, in-window rows return.
            return frb_release_package.parse_package(
                document, package, instruments=declared, start=start, end=end,
            )

        return fetch_board_package, parse_board_package_window

    # The Board's own release packages (PRATES, H.4.1, H.15, H.10, G.17), not
    # FRED. Each runs only while the US pack itself declares its official-open
    # adapter with redistribution allowed, and only for the instruments it
    # declares there; a package under a rights hold (the H.15 commercial paper
    # rates) never runs. Any other declaration makes no request and stores or
    # serves nothing.
    us_pack = markets.get("US-USD")
    for package in frb_release_package.PACKAGES:
        if not frb_release_package.rights_gate_open(us_pack, package):
            continue
        fetch_board_package, parse_board_package_window = board_package_adapter(
            package, frb_release_package.declared_instruments(us_pack, package),
        )
        add("US-USD", package.adapter_id, package.adapter_id,
            fetch_board_package, parse_board_package_window,
            timeout=package.adapter_timeout_seconds)

    from seiche.sources import bea_nipa

    # BEA nominal GDP from BEA's own flat file runs only while the US pack
    # declares the official-open bea_nipa adapter with redistribution allowed
    # and the GDP instrument on it; any other declaration requests nothing.
    if bea_nipa.rights_gate_open(markets.get("US-USD")):

        def parse_bea_window(document):
            start, end = request_window(timezone_name="America/New_York")
            if not backfill:
                # A quarter appears a month after it ends and is revised for
                # years; routine runs keep the last 400 days of vintages.
                start = end - timedelta(days=400)
            return tuple(point for point in bea_nipa.parse_document(document)
                         if start <= point.event_time <= end)

        add("US-USD", bea_nipa.ADAPTER_ID, bea_nipa.ADAPTER_ID,
            bea_nipa.fetch_documents, parse_bea_window, timeout=240.0)

    from seiche.sources import bls_cpi

    # BLS CPI is built but held: accepting the BLS.gov Terms of Service is an
    # owner decision. Until the hold is removed and the US pack declares an
    # allowed record, no request is made and nothing is stored or served.
    if bls_cpi.rights_gate_open(markets.get("US-USD")):
        bls_declared = bls_cpi.declared_instruments(markets.get("US-USD"))

        def bls_window():
            start, end = request_window(timezone_name="America/New_York")
            # Monthly values appear weeks after their label and are revised.
            return (start if backfill else end - timedelta(days=400)), end

        async def fetch_bls_cpi(client):
            start, end = bls_window()
            first_year = max(start.year, end.year - bls_cpi.MAX_YEARS_PER_REQUEST + 1)
            return await bls_cpi.fetch_documents(client, first_year, end.year)

        def parse_bls_cpi_window(document):
            start, end = bls_window()
            return tuple(point for point in bls_cpi.parse_document(document)
                         if point.instrument_id in bls_declared
                         and start <= point.event_time <= end)

        add("US-USD", bls_cpi.ADAPTER_ID, bls_cpi.ADAPTER_ID,
            fetch_bls_cpi, parse_bls_cpi_window, timeout=90.0)

    from seiche.sources import treasury_par_yields

    # Treasury's own par yield curve runs only while the US pack itself
    # declares the official-open treasury_par_yields adapter with
    # redistribution allowed, and only for the tenors it declares there.
    # Routine runs read the month documents of the window; a backfill reads
    # whole years. Any other declaration makes no request and serves nothing.
    if treasury_par_yields.rights_gate_open(markets.get("US-USD")):
        treasury_declared = treasury_par_yields.declared_instruments(markets.get("US-USD"))

        async def fetch_treasury_par_yields(client):
            start, end = request_window(timezone_name="America/New_York")
            return await treasury_par_yields.fetch_documents(
                client, treasury_par_yields.document_urls(start, end, by_year=backfill))

        def parse_treasury_par_window(document):
            start, end = request_window(timezone_name="America/New_York")
            return tuple(point for point in treasury_par_yields.parse_document(document)
                         if point.instrument_id in treasury_declared
                         and start <= point.event_time <= end)

        add("US-USD", treasury_par_yields.ADAPTER_ID, treasury_par_yields.ADAPTER_ID,
            fetch_treasury_par_yields, parse_treasury_par_window, timeout=120.0)

    from seiche.sources import fed_cp

    # Board commercial paper rates are implemented but stay off: the release is
    # derived from data supplied by DTCC, and no allowed rights record covers
    # it. Until the US pack itself declares one, no request is made and nothing
    # is stored or served.
    if fed_cp.rights_gate_open(markets.get("US-USD")):
        fed_cp_declared = fed_cp.declared_instruments(markets.get("US-USD"))

        def parse_fed_cp_window(document):
            start, end = request_window(timezone_name="America/New_York")
            return tuple(point for point in fed_cp.parse_document(document)
                         if point.instrument_id in fed_cp_declared
                         and start <= point.event_time <= end)

        add("US-USD", fed_cp.ADAPTER_ID, fed_cp.ADAPTER_ID,
            fed_cp.fetch_document, parse_fed_cp_window, timeout=150.0)

    fred_base = "https://fred.stlouisfed.org/graph/fredgraph.csv"
    fred_daily = {
        "US.FED.IORB": "IORB",
        "US.NYFED.SOFR": "SOFR",
        "US.NYFED.EFFR": "EFFR",
        "US.FED.POLICY_CEILING": "DFEDTARU",
        "US.TREASURY.TBILL_3M": "DTB3",
        "US.CP.NONFINANCIAL_3M": "DCPN3M",
    }

    async def fetch_fred_daily(client):
        start, _ = request_window()
        return await get_documents(
            client,
            (
                (
                    instrument,
                    fred_base,
                    {"id": series, "cosd": start.isoformat()},
                )
                for instrument, series in fred_daily.items()
            ),
        )

    async def fetch_fred_weekly(client):
        start, _ = request_window()
        return await get_documents(
            client,
            (
                (
                    "US.FED.RESERVE_BALANCES",
                    fred_base,
                    {"id": "WRESBAL", "cosd": start.isoformat()},
                ),
            ),
        )

    add("US-USD", "fred_daily", "fred", fetch_fred_daily, parse_fred_csv)
    add("US-USD", "fred_weekly", "fred", fetch_fred_weekly, parse_fred_csv)

    async def fetch_nyfed_rates(client):
        start, end = request_window()
        return await get_documents(
            client,
            (
                (
                    "nyfed_secured_rates",
                    "https://markets.newyorkfed.org/api/rates/secured/all/search.json",
                    {"startDate": start.isoformat(), "endDate": end.isoformat()},
                ),
            ),
        )

    async def fetch_nyfed_unsecured_rates(client):
        start, end = request_window()
        return await get_documents(
            client,
            (
                (
                    "nyfed_unsecured_rates",
                    "https://markets.newyorkfed.org/api/rates/unsecured/all/search.json",
                    {"startDate": start.isoformat(), "endDate": end.isoformat()},
                ),
            ),
        )

    async def fetch_nyfed_facilities(client):
        # The public endpoint accepts at most 500 results (1,000/1,200 return
        # HTTP 400). This reaches roughly one year of standing-facility
        # operations at current cadence and fails neither the US pack nor its
        # siblings during the one-time canonical import.
        # The overnight reverse repo (ON RRP) results come from the same
        # publisher API, terms and adapter; one operation a day makes 500
        # reach about two years and 120 about six months.
        count = 500 if backfill else 120
        return await get_documents(
            client,
            (
                (
                    "nyfed_repo_operations",
                    NYFED_REPO_RESULTS_URI.format(count=count),
                    None,
                ),
                (
                    "nyfed_reverse_repo_operations",
                    NYFED_REVERSE_REPO_RESULTS_URI.format(count=count),
                    None,
                ),
            ),
        )

    def parse_nyfed_unsecured_with_target_range(document):
        # The EFFR rows also carry the FOMC target range. It is parsed apart
        # so the signed NY Fed history archive keeps its fixed instruments.
        return (
            *parse_nyfed_unsecured_rates(document),
            *parse_nyfed_target_range(document),
        )

    add("US-USD", "nyfed_rates", "nyfed_rates", fetch_nyfed_rates, parse_nyfed_rates)
    add(
        "US-USD",
        "nyfed_unsecured_rates",
        "nyfed_unsecured_rates",
        fetch_nyfed_unsecured_rates,
        parse_nyfed_unsecured_with_target_range,
    )
    add(
        "US-USD",
        "nyfed_facilities",
        "nyfed_facilities",
        fetch_nyfed_facilities,
        parse_nyfed_facilities,
    )

    async def fetch_fiscaldata(client):
        start, _ = request_window()
        uri = (
            "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
            "v1/accounting/dts/operating_cash_balance"
        )
        common = {
            "filter": (
                f"record_date:gte:{start.isoformat()},account_type:in:("
                "Treasury General Account (TGA) Opening Balance,"
                "Treasury General Account (TGA),Federal Reserve Account)"
            ),
            "fields": "record_date,account_type,open_today_bal",
            "sort": "record_date",
            "page[size]": 1000,
        }
        documents = []
        page = 1
        total_pages = 1
        while page <= total_pages:
            response = await client.get(uri, params={**common, "page[number]": page})
            response.raise_for_status()
            payload = response.json()
            total_pages = min(
                int((payload.get("meta") or {}).get("total-pages", 1)), 20
            )
            documents.append(
                FetchedDocument(
                    str(response.url),
                    "application/json",
                    response.content,
                    f"tga-page-{page}",
                )
            )
            page += 1
        return tuple(documents)

    add("US-USD", "fiscaldata", "fiscaldata", fetch_fiscaldata, parse_fiscal_tga)

    ecb_base = "https://data-api.ecb.europa.eu/service/data"

    def ecb_fetcher(series: dict[str, str]):
        async def fetch(client):
            start, _ = request_window()
            return await get_documents(
                client,
                (
                    (
                        instrument,
                        f"{ecb_base}/{remote}",
                        {"format": "csvdata", "startPeriod": start.isoformat()},
                    )
                    for instrument, remote in series.items()
                ),
            )

        return fetch

    add(
        "EA-EUR",
        "ecb_benchmark",
        "ecb_benchmark",
        ecb_fetcher(
            {
                "EA.ECB.ESTR": "EST/B.EU000A2X2A25.WT",
                "EA.ECB.ESTR_VOLUME": "EST/B.EU000A2X2A25.TT",
                # Distribution published with the rate (strict parser).
                "EA.ECB.ESTR_P25": "EST/B.EU000A2X2A25.R25",
                "EA.ECB.ESTR_P75": "EST/B.EU000A2X2A25.R75",
                "EA.ECB.ESTR_TRANSACTIONS": "EST/B.EU000A2X2A25.NT",
                "EA.ECB.ESTR_ACTIVE_BANKS": "EST/B.EU000A2X2A25.NB",
                "EA.ECB.ESTR_TOP5_SHARE": "EST/B.EU000A2X2A25.VL",
            }
        ),
        parse_ecb_benchmark,
    )
    add(
        "EA-EUR",
        "ecb_policy",
        "ecb_policy",
        ecb_fetcher(
            {
                "EA.ECB.DFR": "FM/D.U2.EUR.4F.KR.DFR.LEV",
                "EA.ECB.MRO": "FM/D.U2.EUR.4F.KR.MRR_FR.LEV",
                "EA.ECB.MLF": "FM/D.U2.EUR.4F.KR.MLFR.LEV",
            }
        ),
        parse_ecb_csv,
    )
    add(
        "EA-EUR",
        "ecb_liquidity",
        "ecb_liquidity",
        ecb_fetcher({
            "EA.ECB.EXCESS_LIQUIDITY": "ILM/D.U2.C.EXLIQ.U2.EUR",
            # Eurosystem total assets, weekly, the series FRED copies as
            # ECBASSETSW; that copy stays metadata-only.
            ECB_EUROSYSTEM_TOTAL_ASSETS_ID: "ILM/W.U2.C.T000000.Z5.Z01",
        }),
        parse_ecb_liquidity,
    )

    boe_base = (
        "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
    )

    def boe_fetcher(instrument: str, code: str):
        async def fetch(client):
            start, _ = request_window()
            return await get_documents(
                client,
                (
                    (
                        instrument,
                        boe_base,
                        {
                            "csv.x": "yes",
                            "Datefrom": start.strftime("%d/%b/%Y"),
                            "Dateto": "now",
                            "SeriesCodes": code,
                            "CSVF": "TN",
                            "UsingCodes": "Y",
                            "VPD": "Y",
                            "VFD": "N",
                        },
                    ),
                ),
            )

        return fetch

    add(
        "UK-GBP",
        "boe_sonia",
        "boe_sonia",
        boe_fetcher("GB.BOE.SONIA", "IUDSOIA"),
        parse_boe_csv,
    )
    async def fetch_boe_policy(client):
        start, end = request_window()
        # Maintenance-period and monthly series appear weeks after their
        # labels, so a 45-day window would often hold none of them.
        periodic_start = start if backfill else end - timedelta(days=400)
        bank_rate = {
            "csv.x": "yes",
            "Datefrom": start.strftime("%d/%b/%Y"),
            "Dateto": "now",
            "SeriesCodes": "IUDBEDR",
            "CSVF": "TN",
            "UsingCodes": "Y",
            "VPD": "Y",
            "VFD": "N",
        }
        return await get_documents(
            client,
            (
                ("GB.BOE.BANK_RATE", boe_base, bank_rate),
                *(
                    (
                        label,
                        boe_base,
                        {
                            "CodeVer": "new",
                            "xml.x": "yes",
                            "Datefrom": periodic_start.strftime("%d/%b/%Y"),
                            "Dateto": "now",
                            "SeriesCodes": code,
                            "UsingCodes": "Y",
                            "VPD": "Y",
                            "VFD": "N",
                        },
                    )
                    for label, (code, _) in BOE_POLICY_XML_SERIES.items()
                ),
            ),
        )

    def parse_boe_policy(document):
        if document.label == "GB.BOE.BANK_RATE":
            return parse_boe_csv(document)
        return parse_boe_xml(document)

    add("UK-GBP", "boe_policy", "boe_policy", fetch_boe_policy, parse_boe_policy)

    rba_f1 = "https://www.rba.gov.au/statistics/tables/xls/f01d.xlsx"
    rba_a2 = "https://www.rba.gov.au/statistics/tables/xls/a02hist.xlsx"

    async def fetch_rba_cash(client):
        return await get_documents(client, (("rba_cash", rba_f1, None),))

    async def fetch_rba_policy(client):
        return await get_documents(
            client,
            (("rba_policy_daily", rba_f1, None), ("rba_policy_changes", rba_a2, None)),
        )

    add("AU-AUD", "rba_cash", "rba_cash", fetch_rba_cash, parse_rba_workbook, 90)
    add("AU-AUD", "rba_policy", "rba_policy", fetch_rba_policy, parse_rba_workbook, 90)

    boj_base = "https://www.stat-search.boj.or.jp/ssi/mtshtml/csv"

    async def fetch_boj_rates(client):
        return await get_documents(
            client,
            (
                ("JP.BOJ.TONA", f"{boj_base}/fm01_d_1_en.csv", None),
                ("JP.BOJ.BASIC_LOAN", f"{boj_base}/ir01_d_1_en.csv", None),
            ),
        )

    async def fetch_boj_accounts(client):
        return await get_documents(
            client,
            (("JP.BOJ.CURRENT_ACCOUNTS", f"{boj_base}/md01_m_1_en.csv", None),),
        )

    add("JP-JPY", "boj_rates", "boj_rates", fetch_boj_rates, parse_boj_csv)
    add("JP-JPY", "boj_accounts", "boj_accounts", fetch_boj_accounts, parse_boj_csv)

    def bok_ecos_fetcher(series: dict[str, tuple[str, str]]):
        async def fetch(client):
            bok_start, bok_end = request_window(timezone_name="Asia/Seoul")
            api_key = _bok_ecos_api_key()
            documents: list[FetchedDocument] = []
            for instrument, (stat_code, item_code) in series.items():
                first_row = 1
                total_rows: int | None = None
                while total_rows is None or first_row <= total_rows:
                    last_row = first_row + _BOK_ECOS_PAGE_SIZE - 1
                    uri = (
                        f"{_BOK_ECOS_BASE_URI}/{api_key}/json/en/"
                        f"{first_row}/{last_row}/{stat_code}/D/"
                        f"{bok_start:%Y%m%d}/{bok_end:%Y%m%d}/{item_code}"
                    )
                    request_fault: str | None = None
                    try:
                        response = await client.get(uri, follow_redirects=False)
                    except Exception as exc:  # noqa: BLE001 - credential boundary
                        request_fault = type(exc).__name__
                    if request_fault is not None:
                        # Raise after leaving the except block so the original
                        # credential-bearing request exception is not retained
                        # as __context__ on the public-safe fault.
                        raise BOKECOSSourceError(
                            f"BOK ECOS request failed ({request_fault})"
                        ) from None
                    if not 200 <= response.status_code < 300:
                        # Do not call raise_for_status(): httpx includes the full
                        # request URL, and ECOS puts its credential in that path.
                        raise BOKECOSSourceError(
                            f"BOK ECOS request failed with HTTP {response.status_code}"
                        )
                    if api_key.encode() in response.content:
                        raise BOKECOSSourceError(
                            "BOK ECOS response rejected because it echoed the API credential"
                        )
                    response_fault: str | None = None
                    try:
                        search, rows = _bok_ecos_search_payload(
                            response.content,
                            reject_credential=api_key,
                        )
                    except Exception as exc:  # noqa: BLE001 - credential boundary
                        response_fault = _redact_bok_ecos_credential(
                            f"{type(exc).__name__}: {exc}", api_key
                        )
                    if response_fault is not None:
                        raise BOKECOSSourceError(
                            f"BOK ECOS response validation failed: {response_fault}"
                        ) from None
                    try:
                        reported_total = int(search["list_total_count"])
                    except (KeyError, TypeError, ValueError) as exc:
                        raise ValueError(
                            "BOK ECOS response has no valid list_total_count"
                        ) from exc
                    if total_rows is None:
                        total_rows = reported_total
                    elif reported_total != total_rows:
                        raise ValueError(
                            "BOK ECOS list_total_count changed during pagination"
                        )
                    if total_rows < 1 or not rows:
                        raise ValueError(
                            f"BOK ECOS returned no rows for {instrument!r}"
                        )
                    documents.append(
                        FetchedDocument(
                            _redact_bok_ecos_credential(response.url, api_key),
                            "application/json",
                            response.content,
                            instrument,
                        )
                    )
                    first_row += len(rows)
            return tuple(documents)

        return fetch

    add(
        "KR-KRW",
        "bok_ecos_policy",
        "bok_ecos",
        bok_ecos_fetcher({"KR.BOK.BASE_RATE": _BOK_ECOS_SERIES["KR.BOK.BASE_RATE"]}),
        parse_bok_ecos,
        availability_check=_require_bok_ecos_api_key,
    )
    add(
        "KR-KRW",
        "bok_ecos_money_market",
        "bok_ecos",
        bok_ecos_fetcher(
            {"KR.BOK.CALL_OVERNIGHT_ALL": _BOK_ECOS_SERIES["KR.BOK.CALL_OVERNIGHT_ALL"]}
        ),
        parse_bok_ecos,
        availability_check=_require_bok_ecos_api_key,
    )

    async def fetch_cfets(client):
        collection_day = _cfets_access_today()
        approval = _require_cfets_access_license(today=collection_day)
        end = collection_day
        window_start = start if backfill else max(start, end - timedelta(days=31))

        schema_response = await client.get(
            _CFETS_SCHEMA_ENDPOINT,
            headers={"Referer": "https://www.chinamoney.com.cn/english/bmkfrr/"},
            follow_redirects=False,
        )
        schema_response.raise_for_status()
        fdr_approval = _revalidate_cfets_approval(approval)
        fdr = await client.get(
            _CFETS_FDR007_ENDPOINT,
            headers={"Referer": "https://www.chinamoney.com.cn/english/bmkfrr/"},
            follow_redirects=False,
        )
        fdr.raise_for_status()
        _revalidate_cfets_approval(approval)
        retained_fdr007 = _minimize_cfets_fdr007_payload(
            schema_response.content,
            fdr.content,
            start=window_start,
            end=end,
        )
        fdr_approval = _revalidate_cfets_approval(approval)
        documents = [
            FetchedDocument(
                _cfets_document_uri(fdr.url, fdr_approval),
                "application/vnd.seiche.cfets-retained-projection+json",
                retained_fdr007,
                "CN.CFETS.FDR007",
            )
        ]
        # CFETS states and enforces a one-year maximum per historical query.
        # Use 360 inclusive days to avoid leap-year boundary ambiguity.
        shibor_start = max(window_start, date(2007, 1, 4))
        for chunk_start, chunk_end in bounded_date_windows(
            shibor_start,
            end,
            maximum_days=360,
        ):
            window_approval = _revalidate_cfets_approval(approval)
            shibor = await client.get(
                _CFETS_SHIBOR_ON_ENDPOINT,
                params={
                    "lang": "en",
                    "startDate": chunk_start.isoformat(),
                    "endDate": chunk_end.isoformat(),
                },
                headers={"Referer": "https://www.chinamoney.com.cn/english/bmkshibor/"},
                follow_redirects=False,
            )
            shibor.raise_for_status()
            _revalidate_cfets_approval(approval)
            retained_shibor_on = _minimize_cfets_shibor_on_payload(
                shibor.content,
                start=chunk_start,
                end=chunk_end,
            )
            window_approval = _revalidate_cfets_approval(approval)
            documents.append(
                FetchedDocument(
                    _cfets_document_uri(shibor.url, window_approval),
                    "application/vnd.seiche.cfets-retained-projection+json",
                    retained_shibor_on,
                    "CN.CFETS.SHIBOR_ON",
                )
            )
        return tuple(documents)

    add(
        "CN-CNY",
        "cfets_rates",
        "cfets_rates",
        fetch_cfets,
        parse_cfets_rates,
        90,
        availability_check=_require_cfets_access_license,
    )

    add(
        "HK-HKD",
        "hkma_official",
        "hkma_official",
        _fetch_hkma_documents,
        parse_hkma_json,
    )

    from seiche.sources import rbi

    async def fetch_rbi_rates(client):
        return await get_documents(client, (("rbi_rates", rbi.RATES_URL, None),))

    async def fetch_rbi_sovereign(client):
        return await get_documents(client, (("rbi_sovereign", rbi.HOME_URL, None),))

    add("IN-INR", "rbi_official", "rbi_official", rbi.fetch_money_market, rbi.parse_money_market_document, 90)
    add("IN-INR", "rbi_rates_weekly", "rbi_rates_weekly", fetch_rbi_rates, rbi.parse_weekly_rates, 60)
    add("IN-INR", "rbi_sovereign", "rbi_sovereign", fetch_rbi_sovereign, rbi.parse_sovereign, 60)
    add("IN-INR", "rbi_monthly_curve", "rbi_monthly_curve", rbi.fetch_monthly_curve, rbi.parse_monthly_curve, 90)
    add("IN-INR", "rbi_auctions", "rbi_auctions", rbi.fetch_auctions, rbi.parse_auctions, 90)
    add("IN-INR", "rbi_policy", "rbi_policy", rbi.fetch_policy, rbi.parse_policy_document, 90)

    async def fetch_rbi_liquidity(client):
        return await rbi.fetch_wss(client, credit=False)

    async def fetch_rbi_credit(client):
        return await rbi.fetch_wss(client, credit=True)

    add("IN-INR", "rbi_liquidity_weekly", "rbi_liquidity_weekly", fetch_rbi_liquidity, rbi.parse_wss, 90)
    add("IN-INR", "rbi_credit_fortnightly", "rbi_credit_fortnightly", fetch_rbi_credit, rbi.parse_wss, 90)

    def rbnz_fetcher(label: str):
        async def fetch(client):
            return await _fetch_rbnz_document(
                client,
                label,
                historical_backfill=backfill,
            )

        return fetch

    add(
        "NZ-NZD",
        "rbnz_policy",
        "rbnz_policy",
        rbnz_fetcher("rbnz_policy"),
        parse_rbnz,
        90,
        availability_check=_require_rbnz_access_approval,
    )
    add(
        "NZ-NZD",
        "rbnz_wholesale",
        "rbnz_wholesale",
        rbnz_fetcher("rbnz_wholesale"),
        parse_rbnz,
        90,
        availability_check=_require_rbnz_access_approval,
    )

    async def fetch_mas_sora(client):
        start, end = request_window()
        return await _mas_documents(
            client,
            label="mas_sora",
            columns=(13, 18),
            start_year=start.year,
            end_year=end.year,
            end_month=end.month,
        )

    async def fetch_mas_rates(client):
        start, end = request_window()
        return await _mas_documents(
            client,
            label="mas_rates",
            columns=(10, 11),
            start_year=start.year,
            end_year=end.year,
            end_month=end.month,
        )

    add("SG-SGD", "mas_sora", "mas_sora", fetch_mas_sora, parse_mas_sora, 120)
    add("SG-SGD", "mas_rates", "mas_rates", fetch_mas_rates, parse_mas_rates, 120)

    from seiche.sources.country_funding import build_country_adapters
    adapters.extend(build_country_adapters(
        registry=markets, repository=repository, backfill=backfill, clock=clock,
    ))
    from seiche.sources.rates_sources import build_rates_adapters
    adapters.extend(build_rates_adapters(
        registry=markets, repository=repository, backfill=backfill, clock=clock,
    ))
    from seiche.sources.bank_canada import build_adapters as build_boc_adapters
    adapters.extend(build_boc_adapters(registry=markets, repository=repository, backfill=backfill, clock=clock))
    return tuple(adapters)


from seiche.sources.country_funding import PRODUCTION_KEYS as _COUNTRY_PRODUCTION_KEYS
from seiche.sources.rates_sources import PRODUCTION_KEYS as _RATES_PRODUCTION_KEYS

from seiche import source_decisions as _source_decisions

# Adapters that run only while their owner decision is recorded.
_DECIDED_PRODUCTION_KEYS = frozenset(
    key for key, decision in (
        (("US-USD", "fed_cp"), _source_decisions.FED_CP),
        (("US-USD", "bls_cpi"), _source_decisions.BLS_API),
    ) if _source_decisions.allows(decision)
)

PRODUCTION_ADAPTER_KEYS = frozenset({("CA-CAD", "boc_valet")}) | _DECIDED_PRODUCTION_KEYS | _COUNTRY_PRODUCTION_KEYS | _RATES_PRODUCTION_KEYS | frozenset(
    {
        ("US-USD", "fed_prates"),
        ("US-USD", "fed_h41"),
        ("US-USD", "fed_h15"),
        ("US-USD", "fed_h10"),
        ("US-USD", "fed_g17"),
        ("US-USD", "bea_nipa"),
        ("US-USD", "treasury_par_yields"),
        ("US-USD", "fred_daily"),
        ("US-USD", "fred_weekly"),
        ("US-USD", "nyfed_rates"),
        ("US-USD", "nyfed_unsecured_rates"),
        ("US-USD", "nyfed_facilities"),
        ("US-USD", "fiscaldata"),
        ("EA-EUR", "ecb_benchmark"),
        ("EA-EUR", "ecb_policy"),
        ("EA-EUR", "ecb_liquidity"),
        ("UK-GBP", "boe_sonia"),
        ("UK-GBP", "boe_policy"),
        ("JP-JPY", "boj_rates"),
        ("JP-JPY", "boj_accounts"),
        ("KR-KRW", "bok_ecos_policy"),
        ("KR-KRW", "bok_ecos_money_market"),
        ("CN-CNY", "cfets_rates"),
        ("HK-HKD", "hkma_official"),
        ("IN-INR", "rbi_official"),
        ("IN-INR", "rbi_rates_weekly"),
        ("IN-INR", "rbi_sovereign"),
        ("IN-INR", "rbi_monthly_curve"),
        ("IN-INR", "rbi_auctions"),
        ("IN-INR", "rbi_policy"),
        ("IN-INR", "rbi_liquidity_weekly"),
        ("IN-INR", "rbi_credit_fortnightly"),
        ("AU-AUD", "rba_cash"),
        ("AU-AUD", "rba_policy"),
        ("NZ-NZD", "rbnz_policy"),
        ("NZ-NZD", "rbnz_wholesale"),
        ("SG-SGD", "mas_sora"),
        ("SG-SGD", "mas_rates"),
    }
)
