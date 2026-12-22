"""The hosted PostgreSQL check keeps secrets, refuses real data and spots a bad row."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytest.importorskip("psycopg", reason="the postgres extra is not installed")

from seiche.domain.observation import evidence_sha256
from seiche.markets.registry import default_registry
from seiche.repository import PostgresMarketRepository

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "scripts" / "check_hosted_postgres.py"
HOSTED = (
    "postgresql://fixture_owner:not%2Fa%20secret@ep-fixture-host-1234-pooler."
    "region.example.test/fixture_db"
)
HOSTED_PARTS = (
    "fixture_owner", "not%2Fa%20secret", "not/a secret", "ep-fixture-host-1234",
    "region.example.test", "fixture_db",
)
LIBPQ_VARIABLES = (
    "PGHOST", "PGHOSTADDR", "PGPORT", "PGUSER", "PGPASSWORD", "PGDATABASE", "PGSERVICE",
    "PGSSLMODE", "PGOPTIONS",
)
needs_postgres = pytest.mark.skipif(
    not os.getenv("SEICHE_TEST_POSTGRES_URL"),
    reason="SEICHE_TEST_POSTGRES_URL is not configured",
)


def _load():
    spec = importlib.util.spec_from_file_location("test_check_hosted_postgres_script", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


script = _load()


@pytest.fixture(autouse=True)
def _no_ambient_connection(monkeypatch):
    for name in (script.DSN_VARIABLE, *LIBPQ_VARIABLES):
        monkeypatch.delenv(name, raising=False)


def _forbid_connections(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("the check must refuse before it connects")

    monkeypatch.setattr(PostgresMarketRepository, "_connect", forbidden)


# Redaction


def test_redaction_removes_every_part_of_the_connection_string():
    _, settings = script.connection_settings(HOSTED)
    message = (
        f'{HOSTED} connection to server at "ep-fixture-host-1234-pooler.region.example.test" '
        "(2001:db8::7), port 5432 failed: FATAL: password authentication failed for user "
        "'fixture_owner' (not/a secret) on \"fixture_db\"\n"
        "- host: 'x', port: '5432', hostaddr: '2001:db8::7': endpoint ep-fixture-host-1234 "
        "at 203.0.113.9"
    )
    cleaned = script.redact(message, HOSTED, settings)
    for private in (*HOSTED_PARTS, "2001:db8::7", "203.0.113.9"):
        assert private not in cleaned
    assert "port 5432 failed: FATAL: password authentication failed" in cleaned
    assert "\n" not in cleaned


def test_redaction_keeps_the_clocks_a_reader_has_to_compare():
    _, settings = script.connection_settings(HOSTED)
    message = "collected: wrote '2026-01-05T09:30:17+00:00', read '2026-01-05T09:30:00+00:00'"
    assert script.redact(message, HOSTED, settings) == message


def test_a_failed_connection_prints_no_part_of_the_string(monkeypatch, capsys):
    # Port 1 on the loopback address: a real driver error with no network use.
    dsn = "postgresql://fixture_owner:not%2Fa%20secret@127.0.0.1:1/fixture_db?connect_timeout=2"
    monkeypatch.setenv(script.DSN_VARIABLE, dsn)
    assert script.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("FAIL: OperationalError: ")
    for private in (*HOSTED_PARTS[:3], "fixture_db", "127.0.0.1", dsn):
        assert private not in captured.err


def test_a_malformed_string_is_refused_without_quoting_it(monkeypatch, capsys):
    monkeypatch.setenv(script.DSN_VARIABLE, "postgresql://fixture_owner:bad%zzsecret@host/db")
    assert script.main([]) == 2
    assert capsys.readouterr().err == (
        "REFUSED: SEICHE_DATABASE_URL is not a valid PostgreSQL connection string\n"
    )


def test_the_string_is_read_from_the_environment_only(monkeypatch, capsys):
    _forbid_connections(monkeypatch)
    monkeypatch.setenv(script.DSN_VARIABLE, HOSTED + "?sslmode=require")
    assert script.main([HOSTED]) == 2
    captured = capsys.readouterr()
    assert "takes no arguments" in captured.err
    assert not any(private in captured.out + captured.err for private in HOSTED_PARTS)


def test_a_missing_string_is_refused_instead_of_checking_sqlite(capsys):
    assert script.main([]) == 2
    assert capsys.readouterr().err == "REFUSED: SEICHE_DATABASE_URL is not set\n"


# TLS


@pytest.mark.parametrize(
    "dsn",
    [
        HOSTED,
        HOSTED + "?sslmode=disable",
        HOSTED + "?sslmode=allow",
        HOSTED + "?sslmode=prefer",
        "host=203.0.113.9 dbname=fixture_db",
        "host=localhost hostaddr=203.0.113.9 dbname=fixture_db",
        "host=localhost,db.example.test dbname=fixture_db",
    ],
)
def test_another_machine_without_required_tls_is_refused(monkeypatch, capsys, dsn):
    _forbid_connections(monkeypatch)
    monkeypatch.setenv(script.DSN_VARIABLE, dsn)
    assert script.main([]) == 2
    error = capsys.readouterr().err
    assert "does not require TLS" in error
    assert "203.0.113.9" not in error and "example.test" not in error


def test_a_tls_mode_or_host_set_only_in_the_shell_does_not_pass(monkeypatch):
    # The service may start from another environment, so the string must say it.
    monkeypatch.setenv("PGSSLMODE", "require")
    with pytest.raises(script.Refused, match="does not require TLS"):
        script.require_tls_off_this_machine(*script.connection_settings(HOSTED))
    monkeypatch.setenv("PGHOST", "db.example.test")
    with pytest.raises(script.Refused, match="does not require TLS"):
        script.require_tls_off_this_machine(*script.connection_settings("dbname=fixture_db"))


def test_a_service_file_cannot_hide_the_host():
    with pytest.raises(script.Refused, match="service file"):
        script.require_tls_off_this_machine({}, {"service": "fixture"})


@pytest.mark.parametrize(
    "dsn",
    [
        HOSTED + "?sslmode=require",
        HOSTED + "?sslmode=require&channel_binding=require",
        HOSTED + "?sslmode=verify-ca",
        HOSTED + "?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt",
        "postgresql://localhost/fixture_db",
        "postgresql://127.0.0.1/fixture_db",
        "postgresql://[::1]/fixture_db",
        "postgresql:///fixture_db?host=/var/run/postgresql",
        "dbname=fixture_db",
    ],
)
def test_required_tls_or_this_machine_is_accepted(dsn):
    script.require_tls_off_this_machine(*script.connection_settings(dsn))


# Refusing real data


class _FakeDatabase:
    """Answer the four questions the inspection asks; record every statement."""

    def __init__(self, tables: dict[str, set[str]]):
        self.tables = tables
        self.statements: list[str] = []
        self.pgconn = SimpleNamespace(ssl_in_use=True)

    @contextmanager
    def _connect(self, *, connect_timeout=None):
        assert connect_timeout == script.CONNECT_TIMEOUT_SECONDS
        yield self

    def execute(self, statement, parameters=()):
        self.statements.append(statement)
        if statement == "SHOW server_version":
            answer = "17.7 (fixture build)"
        elif statement.startswith("SELECT to_regclass"):
            answer = parameters[0] if parameters[0] in self.tables else None
        elif statement.startswith("SELECT EXISTS"):
            rows = self.tables[statement.split(" FROM ")[1].split()[0].rstrip(")")]
            answer = bool(rows - set(parameters))
        else:
            assert statement == "SET TRANSACTION READ ONLY"
            answer = None
        return SimpleNamespace(fetchone=lambda: (answer,))


def test_the_inspection_covers_every_seiche_table():
    assert len(script.SEICHE_TABLES) == script._POSTGRES_SCHEMA.count("CREATE TABLE") == 9
    database = _FakeDatabase({table: set() for table in script.SEICHE_TABLES})
    assert script.inspect_database(database) == ("17.7", True)
    assert database.statements[0] == "SET TRANSACTION READ ONLY"
    asked = [item for item in database.statements if item.startswith("SELECT EXISTS")]
    assert len(asked) == len(script.SEICHE_TABLES)


@pytest.mark.parametrize("table", script.SEICHE_TABLES)
def test_a_row_in_any_seiche_table_refuses_the_database(table):
    with pytest.raises(script.Refused, match=f"already holds Seiche data .table {table}."):
        script.inspect_database(_FakeDatabase({table: {"US-USD"}}))


def test_an_empty_database_and_an_earlier_example_row_are_accepted():
    assert script.inspect_database(_FakeDatabase({})) == ("17.7", True)
    earlier = _FakeDatabase({"canonical_observations": {script.EXAMPLE.market_id}})
    assert script.inspect_database(earlier) == ("17.7", True)


def test_the_example_belongs_to_no_market_pack():
    assert script.EXAMPLE.market_id == "EXAMPLE-XTS"
    assert script.EXAMPLE.market_id not in {
        pack.market_id for pack in default_registry().list()
    }


# Spotting a bad row


@pytest.mark.parametrize(
    ("field", "stored", "label"),
    [
        ("value", "100.2500001", "value"),
        ("event_time", "2026-01-01T18:30:00+00:00", "observation date"),
        ("source_publication_time", None, "published"),
        ("knowledge_time", "2026-01-05T09:30:00+00:00", "collected"),
        ("source", "another-source", "source"),
        ("evidence_hash", "0" * 64, "evidence_hash"),
    ],
)
def test_one_changed_field_is_reported(field, stored, label):
    expected = script.EXAMPLE.to_record()
    assert script.differences(expected, [dict(expected)]) == []
    problems = script.differences(expected, [{**expected, field: stored}])
    assert problems == [f"{label}: wrote {expected[field]!r}, read {stored!r}"]


def test_a_missing_or_repeated_row_is_reported():
    expected = script.EXAMPLE.to_record()
    assert script.differences(expected, []) == [
        "expected 1 example row, the new process read 0"
    ]
    assert script.differences(expected, [expected, expected]) == [
        "expected 1 example row, the new process read 2"
    ]


def test_a_mismatch_makes_the_command_fail(monkeypatch, capsys):
    monkeypatch.setenv(script.DSN_VARIABLE, HOSTED + "?sslmode=require")
    monkeypatch.setattr(script, "inspect_database", lambda _repository: ("17.7", True))
    monkeypatch.setattr(PostgresMarketRepository, "save_observations", lambda *_args: 1)
    changed = {**script.EXAMPLE.to_record(), "value": "100.26"}
    monkeypatch.setattr(script, "read_back_in_new_process", lambda: [changed])
    assert script.main([]) == 1
    captured = capsys.readouterr()
    assert captured.err == "FAIL: value: wrote '100.25', read '100.26'\n"
    assert "PASS" not in captured.out


# Against a real server


@pytest.fixture
def isolated_dsn():
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    base_dsn = os.environ["SEICHE_TEST_POSTGRES_URL"]
    schema = "hosted_check_" + uuid4().hex
    with psycopg.connect(base_dsn) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        yield make_conninfo(base_dsn, options=f"-csearch_path={schema}")
    finally:
        with psycopg.connect(base_dsn) as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def _run(dsn: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        env={**os.environ, script.DSN_VARIABLE: dsn},
        capture_output=True, text=True, timeout=120, check=False,
    )


@needs_postgres
def test_a_new_process_reads_back_the_row_and_a_second_run_keeps_it(isolated_dsn):
    first = _run(isolated_dsn)
    assert (first.returncode, first.stderr) == (0, "")
    assert first.stdout.startswith("PASS: a new process read back the same row\n")
    assert "written now" in first.stdout
    for text in ("100.25", "2026-01-02T00:00:00+00:00", "2026-01-05T09:30:17+00:00",
                 "seiche-hosted-postgres-example"):
        assert text in first.stdout
    assert isolated_dsn not in first.stdout

    second = _run(isolated_dsn)
    assert second.returncode == 0
    assert "already there from an earlier run" in second.stdout
    assert PostgresMarketRepository(isolated_dsn).load_observation_revisions_as_of(
        script.EXAMPLE.market_id, script.EXAMPLE.knowledge_time + timedelta(days=1)
    ) == [script.EXAMPLE]


@needs_postgres
def test_real_rows_are_refused_and_nothing_is_added(isolated_dsn):
    repository = PostgresMarketRepository(isolated_dsn)
    other = replace(
        script.EXAMPLE, market_id="US-USD", currency="USD", source="fixture-other-source",
        evidence_hash=evidence_sha256("another fixture row"),
    )
    assert repository.save_observations([other]) == 1
    result = _run(isolated_dsn)
    assert (result.returncode, result.stdout) == (2, "")
    assert "already holds Seiche data (table canonical_observations)" in result.stderr
    with repository._connect() as connection:
        assert connection.execute(
            "SELECT market_id FROM canonical_observations"
        ).fetchall() == [("US-USD",)]


@needs_postgres
def test_a_row_changed_in_the_database_fails_the_check(isolated_dsn):
    assert _run(isolated_dsn).returncode == 0
    with PostgresMarketRepository(isolated_dsn)._connect() as connection:
        connection.execute("UPDATE canonical_observations SET value = 100.26")
    result = _run(isolated_dsn)
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr.startswith("FAIL: the new process could not read the row back: ")
    assert "record_hash mismatch" in result.stderr


@needs_postgres
def test_the_read_back_reports_the_process_that_read_it(isolated_dsn):
    assert _run(isolated_dsn).returncode == 0
    result = subprocess.run(
        [sys.executable, str(SCRIPT), script.READ_BACK],
        env={**os.environ, script.DSN_VARIABLE: isolated_dsn},
        capture_output=True, text=True, timeout=120, check=False,
    )
    answer = json.loads(result.stdout)
    assert answer["pid"] != os.getpid()
    assert answer["rows"] == [script.EXAMPLE.to_record()]
