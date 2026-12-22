"""Check that Seiche can keep and reopen an observation in your own PostgreSQL.

Usage: SEICHE_DATABASE_URL=... python backend/scripts/check_hosted_postgres.py

Run it once against a new, empty database, before the first collection. It
writes one dated example row through Seiche's own repository, starts a second
Python process that opens the database again, and compares what that process
reads with what was written. Running it again reads the same row back.

The connection string comes from SEICHE_DATABASE_URL only. It is never taken as
an argument and never printed; messages from the driver are redacted.

The row cannot be mistaken for market data. Its market id is EXAMPLE-XTS: XTS
is the ISO 4217 code reserved for testing, and no Seiche market pack uses it.
To remove it:

    DELETE FROM canonical_observations WHERE market_id = 'EXAMPLE-XTS';

Exit codes: 0 the row matched, 1 the check failed, 2 the check refused to start.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seiche.domain.observation import (  # noqa: E402
    CanonicalUnit,
    ConnectorClassification,
    Observation,
    QualityState,
    RedistributionStatus,
    SemanticRole,
    StalenessState,
    evidence_sha256,
)
from seiche.repository import (  # noqa: E402
    _POSTGRES_SCHEMA,
    PostgresMarketRepository,
    get_repository,
)

DSN_VARIABLE = "SEICHE_DATABASE_URL"
READ_BACK = "--read-back"
CONNECT_TIMEOUT_SECONDS = 15
READ_BACK_TIMEOUT_SECONDS = 120
TLS_MODES = frozenset({"require", "verify-ca", "verify-full"})
# Everything that identifies or opens the database. Ports, TLS modes and
# certificate paths stay readable because they are what a reader has to fix.
PRIVATE_SETTINGS = (
    "password", "user", "host", "hostaddr", "dbname", "options", "sslpassword",
)
REDACTED = "[redacted]"
SEICHE_TABLES = tuple(
    re.findall(r"CREATE TABLE IF NOT EXISTS ([a-z_]+)", _POSTGRES_SCHEMA)
)

# CURRENCY_INDEX is reference context that no funding engine reads. The three
# clocks differ, so a store that swapped or truncated one would be caught.
EXAMPLE = Observation(
    market_id="EXAMPLE-XTS",
    monetary_area_id="EXAMPLE",
    jurisdiction_codes=("ZZ",),  # user-assigned in ISO 3166-1, never a country
    currency="XTS",
    instrument_id="EXAMPLE.HOSTED.POSTGRES.CHECK",
    semantic_role=SemanticRole.CURRENCY_INDEX,
    value="100.25",
    canonical_unit=CanonicalUnit.INDEX_POINTS,
    rate_compounding=None,
    day_count=None,
    event_time=datetime(2026, 1, 2, tzinfo=UTC),
    source_publication_time=datetime(2026, 1, 5, 8, 0, tzinfo=UTC),
    knowledge_time=datetime(2026, 1, 5, 9, 30, 17, tzinfo=UTC),
    revision_id="hosted-postgres-example-v1",
    source="seiche-hosted-postgres-example",
    evidence_hash=evidence_sha256("Seiche hosted PostgreSQL example; not market data"),
    connector_classification=ConnectorClassification.TENANT_PROVIDED,
    redistribution_status=RedistributionStatus.PROHIBITED,
    quality=QualityState.PROVISIONAL,
    staleness=StalenessState.UNKNOWN,
)
SHOWN_FIELDS = (
    ("value", "value"),
    ("observation date", "event_time"),
    ("published", "source_publication_time"),
    ("collected", "knowledge_time"),
    ("source", "source"),
)


class Refused(RuntimeError):
    """The check did not start. Its message never quotes a connection setting."""


class Failed(RuntimeError):
    """The database did not return the row that was written."""


def connection_settings(dsn: str) -> tuple[dict[str, str], dict[str, str]]:
    """Return what the string says, and what libpq will use once defaults apply."""
    try:
        from psycopg import pq
        from psycopg.conninfo import conninfo_to_dict
    except ImportError:
        raise Refused(
            "the PostgreSQL driver is missing; install the backend with its postgres extra"
        ) from None
    try:
        stated = {key: str(value) for key, value in conninfo_to_dict(dsn).items()}
        effective = {
            option.keyword.decode(): option.val.decode()
            for option in pq.Conninfo.get_defaults()
            if option.val is not None
        }
    except Exception:  # the driver quotes the broken part, so do not repeat it
        raise Refused(f"{DSN_VARIABLE} is not a valid PostgreSQL connection string") from None
    effective.update(stated)
    return stated, effective


def _is_this_machine(name: str) -> bool:
    if not name or name.startswith(("/", "@")) or name.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def require_tls_off_this_machine(
    stated: Mapping[str, str], effective: Mapping[str, str]
) -> None:
    """Refuse to send a password or a row to another machine without TLS.

    libpq's default, sslmode=prefer, silently falls back to plain text, so the
    mode has to be in the string itself: that is what the service will read.
    """
    if effective.get("service"):
        raise Refused("name the host in the connection string, not in a service file")
    names = [
        name.strip()
        for key in ("host", "hostaddr")
        for name in effective.get(key, "").split(",")
    ]
    if all(_is_this_machine(name) for name in names):
        return
    if stated.get("sslmode") not in TLS_MODES:
        raise Refused(
            "the database is on another machine and the connection string does not "
            "require TLS; add sslmode=verify-full with sslrootcert, or at least "
            "sslmode=require"
        )


def redact(text: str, dsn: str, settings: Mapping[str, str]) -> str:
    """Remove the connection string, its parts and any resolved address."""
    hidden = {dsn}
    for key in PRIVATE_SETTINGS:
        value = settings.get(key, "")
        for part in (value, *value.split(",")):
            hidden.update({part, quote(part), quote(part, safe="")})
            label = part.partition(".")[0]
            if key == "host" and len(label) > 3 and label != "localhost":
                # A provider may name the endpoint without its domain.
                hidden.update({label, label.removesuffix("-pooler")})
    ordered = sorted((part for part in hidden if part), key=len, reverse=True)
    if ordered:
        text = re.sub("|".join(map(re.escape, ordered)), REDACTED, text)
    # The driver resolves the host itself and then quotes the address it tried.
    text = re.sub(r'(server at )"[^"]*"(?: \([^)]*\))?', rf'\1"{REDACTED}"', text)
    text = re.sub(r"(hostaddr: )'[^']*'", rf"\1'{REDACTED}'", text)
    text = re.sub(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])", REDACTED, text)
    return " ".join(text.split())


def inspect_database(repository: PostgresMarketRepository) -> tuple[str, bool]:
    """Read the server version and refuse a database that already holds rows.

    This runs before Seiche creates its tables, in a read-only transaction, so
    a refused database is left exactly as it was found.
    """
    with repository._connect(connect_timeout=CONNECT_TIMEOUT_SECONDS) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        version = str(connection.execute("SHOW server_version").fetchone()[0]).split()[0]
        encrypted = bool(connection.pgconn.ssl_in_use)
        for table in SEICHE_TABLES:
            if connection.execute("SELECT to_regclass(%s)::text", (table,)).fetchone()[0] is None:
                continue
            if table == "canonical_observations":
                query = f"SELECT EXISTS (SELECT 1 FROM {table} WHERE market_id <> %s)"
                parameters: tuple[str, ...] = (EXAMPLE.market_id,)
            else:
                query, parameters = f"SELECT EXISTS (SELECT 1 FROM {table})", ()
            if connection.execute(query, parameters).fetchone()[0]:
                raise Refused(
                    f"this database already holds Seiche data (table {table}); use a new, "
                    "empty database, so that the example never sits beside real rows"
                )
    return version, encrypted


def differences(expected: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """Compare every stored field exactly; an empty list means they are the same."""
    found = list(rows)
    if len(found) != 1:
        return [f"expected 1 example row, the new process read {len(found)}"]
    labels = {field: label for label, field in SHOWN_FIELDS}
    return [
        f"{labels.get(field, field)}: wrote {expected.get(field)!r}, read {found[0].get(field)!r}"
        for field in (*expected, *(key for key in found[0] if key not in expected))
        if expected.get(field) != found[0].get(field)
    ]


def read_back() -> dict[str, Any]:
    """Open the database the way the service does and read the example rows."""
    rows = get_repository().load_observation_revisions_as_of(
        EXAMPLE.market_id, EXAMPLE.knowledge_time
    )
    return {"pid": os.getpid(), "rows": [row.to_record() for row in rows]}


def read_back_in_new_process() -> list[dict[str, Any]]:
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), READ_BACK],
        capture_output=True, text=True, timeout=READ_BACK_TIMEOUT_SECONDS, check=False,
    )
    if result.returncode != 0:
        reason = result.stderr.strip().removeprefix("FAIL: ")
        reason = reason or f"exit code {result.returncode}"
        raise Failed(f"the new process could not read the row back: {reason}")
    answer = json.loads(result.stdout)
    if answer["pid"] == os.getpid():
        raise Failed("the row was not read by a new process")
    return answer["rows"]


def check(dsn: str) -> str:
    repository = PostgresMarketRepository(dsn)
    version, encrypted = inspect_database(repository)
    written = repository.save_observations([EXAMPLE])
    expected = EXAMPLE.to_record()
    problems = differences(expected, read_back_in_new_process())
    if problems:
        raise Failed("; ".join(problems))
    lines = [
        ("server", f"PostgreSQL {version}, TLS {'on' if encrypted else 'off'}"),
        ("row", "written now" if written else "already there from an earlier run"),
        *((label, expected[field]) for label, field in SHOWN_FIELDS),
    ]
    return "\n".join(
        ["PASS: a new process read back the same row",
         *(f"  {label:<17} {text}" for label, text in lines)]
    )


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    dsn = os.environ.get(DSN_VARIABLE, "").strip()
    settings: dict[str, str] = {}
    try:
        if arguments not in ([], [READ_BACK]):
            # Do not echo it: the likeliest stray argument is a connection string.
            raise Refused(f"this script takes no arguments; set {DSN_VARIABLE} instead")
        if not dsn:
            raise Refused(f"{DSN_VARIABLE} is not set")
        stated, settings = connection_settings(dsn)
        require_tls_off_this_machine(stated, settings)
        if arguments == [READ_BACK]:
            print(json.dumps(read_back()))
            return 0
        print(check(dsn))
        return 0
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    except Failed as exc:
        print(f"FAIL: {redact(str(exc), dsn, settings)}", file=sys.stderr)
        return 1
    except Exception as exc:
        reason = redact(f"{type(exc).__name__}: {exc}", dsn, settings)
        print(f"FAIL: {reason}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
