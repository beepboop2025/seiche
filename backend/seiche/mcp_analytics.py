"""Usage analytics for the hosted MCP route (api.seiche.info/mcp); off unless configured.

The streamable-HTTP transport in ``seiche.api`` reports each replied ``initialize``,
``tools/list`` and ``tools/call`` exchange to PostHog MCP analytics through
``posthog.mcp.PostHogMCP``, the SDK's entry point for a hand-written dispatcher.
The local stdio server is never instrumented.

The advertised surface never changes. This module never calls the SDK's
``prepare_tool_list``, ``prepare_tool_call`` or ``prepare_tool_result`` helpers,
which would add an agent-facing ``context`` argument, an ``llm_model`` argument, a
``conversation_id`` argument, output-schema instructions and virtual tools, and the
client is built with each of those features off as well (``capture_model=False``,
``enable_conversation_id=False``, ``collect_feedback=False``). An exchange is read
after its response is built and is never modified.
backend/tests/test_mcp_analytics.py compares initialize, tools/list, prompts/list
and a tool result byte for byte with capture on and off.

What leaves the server, in ``before_send`` and nowhere else: only the events
``$mcp_initialize``, ``$mcp_tools_list`` and ``$mcp_tool_call``; the tool name, or
"unknown"; duration; a bounded outcome class; the client's self-declared name,
version and protocol date on initialize; and the argument names a tool declares,
each with its value only when the value is one of the tool's own enum choices, a
calendar date, or a short code in an identifier argument (series, curve, market and
country codes). Every other value is replaced by "withheld". No response body,
resource content, free text, key, email, IP address, bearer identity or account is
sent. Events are cookieless and personless: the distinct id is PostHog's cookieless
sentinel and person processing is off. PostHog computes a daily-rotating hash from
the connection address it sees (this server's own), the host and the client's
product token, and strips those inputs after hashing; cookieless events without a
user agent and host are dropped at ingestion, so both are sent.

Configuration: ``POSTHOG_PROJECT_TOKEN`` (the public ``phc_`` project token) or
``POSTHOG_PROJECT_TOKEN_FILE`` (a file holding it). Without either, capture is off
and the SDK is never imported. It also stays off in restore-verification
generations (standby, shadow and cutover candidates), whose network guard forbids
outbound connections. Capture is fire and forget on the SDK's own thread, every
SDK error is swallowed, and ``stop`` flushes with a bounded wait at shutdown.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from collections.abc import Callable, Mapping
from datetime import date
from time import monotonic
from typing import Any

_LOG = logging.getLogger("seiche.mcp_analytics")

HOST = "https://us.i.posthog.com"
# PostHog's cookieless hash reads a host; the hosted MCP route lives here.
SITE_HOST = "api.seiche.info"
COOKIELESS_DISTINCT_ID = "$posthog_cookieless"
WITHHELD = "withheld"
SERVER_NAME = "seiche"
SUPER_PROPERTIES = {"product": "seiche", "surface": "mcp"}
EVENTS = frozenset({"$mcp_initialize", "$mcp_tools_list", "$mcp_tool_call"})
RECORDED_METHODS = frozenset({"initialize", "tools/list", "tools/call"})
# seiche.api._mcp_response_class names, less "result".
ERROR_CLASSES = frozenset({
    "tool_error", "invalid_request", "method_not_found", "invalid_params",
    "internal_error", "rpc_error", "invalid_response",
})
# Arguments whose values are identifiers rather than text: series, curve, spread,
# instrument, metric, market and country codes.
IDENTIFIER_ARGUMENTS = {
    "money_market_context": frozenset(
        {"country", "markets", "curve", "spread", "instrument", "metric_id"}
    ),
    "market_workbench": frozenset({"china_series"}),
}
# seiche.api's preactivation rule: standby.enabled() or one of these stateful modes.
RESTORE_MODES = frozenset({"shadow", "cutover_candidate"})

_TOKEN = re.compile(r"phc_[A-Za-z0-9]{20,64}")
_CODE = re.compile(r"[A-Za-z0-9]{1,16}(?:[._-][A-Za-z0-9]{1,16}){0,7}")
_IPV4 = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")
# A long digit run or a 16-character hex run reads as an account number or a key.
_SECRET_SHAPED = re.compile(r"\d{8,}|[0-9a-f]{16,}|[0-9A-F]{16,}")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_LABEL = re.compile(r"@?[A-Za-z0-9][A-Za-z0-9 ._+()/-]{0,63}")
_PRODUCT = re.compile(r"[A-Za-z][A-Za-z0-9._+-]{0,31}(?:/[A-Za-z0-9._+-]{1,24})?")
_VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,6}")

_client: Any = None
_server_version: str | None = None
_lock = threading.Lock()


def enabled() -> bool:
    return _client is not None


def _restore_generation(environ: Mapping[str, str]) -> bool:
    return any(key.startswith("SEICHE_STANDBY_") for key in environ) or (
        environ.get("SEICHE_RAILWAY_STATEFUL_MODE", "").strip() in RESTORE_MODES
    )


def _token(environ: Mapping[str, str]) -> str | None:
    value = environ.get("POSTHOG_PROJECT_TOKEN", "").strip()
    path = environ.get("POSTHOG_PROJECT_TOKEN_FILE", "").strip()
    if not value and path:
        try:
            with open(path, encoding="utf-8") as handle:
                value = handle.read(256).strip()
        except (OSError, UnicodeError):
            _LOG.warning("MCP usage analytics off: the project token file is unreadable")
            return None
    if not value:
        return None
    if not _TOKEN.fullmatch(value):
        # Never a personal (phx_) or secret (phs_) key; the value is not logged.
        _LOG.warning("MCP usage analytics off: the configured value is not a phc_ project token")
        return None
    return value


def start(environ: Mapping[str, str] | None = None, **client_options: Any) -> bool:
    """Start capture when a project token is configured; return whether it is on."""
    global _client, _server_version
    environ = os.environ if environ is None else environ
    with _lock:
        if _client is not None:
            return True
        try:
            if _restore_generation(environ):
                return False
            token = _token(environ)
        except Exception:  # noqa: BLE001 - a bad setting must never stop the server
            _LOG.warning("MCP usage analytics off: its settings could not be read")
            return False
        if token is None:
            return False
        try:
            from posthog.mcp import PostHogMCP

            from seiche import mcp_server

            _server_version = mcp_server._server_version()
            _client = PostHogMCP(
                token,
                host=HOST,
                # The SDK features that would change the advertised surface or a
                # result stay off, and their prepare_* helpers are never called.
                capture_model=False,
                enable_conversation_id=False,
                collect_feedback=False,
                # No $exception events: messages and stacks can carry request text.
                mcp_exception_autocapture=False,
                enable_exception_autocapture=False,
                disable_geoip=True,
                super_properties=dict(SUPER_PROPERTIES),
                super_options={"cookieless_mode": True, "process_person_profile": False},
                before_send=before_send,
                **client_options,
            )
        except Exception:  # noqa: BLE001 - analytics must never stop the server
            _client = None
            _LOG.warning("MCP usage analytics off: the PostHog client could not start")
            return False
    _LOG.info("MCP usage analytics on: cookieless, personless, scrubbed")
    return True


def stop(timeout: float = 5.0) -> None:
    """Flush queued events with a bounded wait, then shut the client down."""
    global _client
    with _lock:
        client, _client = _client, None
    if client is None:
        return

    def finish() -> None:
        try:
            client.flush(timeout_seconds=timeout)
            client.shutdown()
        except Exception:  # noqa: BLE001
            pass

    worker = threading.Thread(target=finish, name="seiche-mcp-analytics-stop", daemon=True)
    worker.start()
    worker.join(timeout + 1.0)


def observe(
    message: Any,
    response: Any,
    started: float,
    user_agent: str | None,
    classify: Callable[[Any], str],
) -> None:
    """Record one replied exchange from the hosted transport. Never raises."""
    client = _client
    if client is None or response is None or not isinstance(message, dict):
        return
    if "id" not in message or message.get("method") not in RECORDED_METHODS:
        return
    try:
        _record(client, message, response, started, user_agent, classify(response))
    except Exception:  # noqa: BLE001 - analytics must never affect a reply
        _LOG.debug("MCP usage event skipped")


def _record(
    client: Any,
    message: dict,
    response: Any,
    started: float,
    user_agent: str | None,
    outcome: str,
) -> None:
    method = message["method"]
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    failed = outcome != "result"
    error_type = outcome if failed and outcome in ERROR_CLASSES else None
    common: dict[str, Any] = {
        "duration_ms": round(max(0.0, monotonic() - started) * 1000.0, 1),
        "properties": {
            "$raw_user_agent": product_token(user_agent),
            "$host": SITE_HOST,
            "$mcp_server_name": SERVER_NAME,
            "$mcp_server_version": _server_version,
        },
    }
    if method == "initialize":
        info = params.get("clientInfo")
        info = info if isinstance(info, dict) else {}
        client.capture_initialize(
            client_name=label(info.get("name")),
            client_version=label(info.get("version")),
            protocol_version=protocol_version(params.get("protocolVersion")),
            **common,
        )
    elif method == "tools/list":
        client.capture_tools_list(
            tool_names=listed_tools(response),
            is_error=failed,
            error_type=error_type,
            **common,
        )
    else:
        name = tool_name(params.get("name"))
        client.capture_tool_call(
            name,
            parameters=reduce_arguments(name, params.get("arguments")),
            is_error=failed,
            error_type=error_type,
            **common,
        )


def _secret_shaped(text: str) -> bool:
    return _SECRET_SHAPED.search(text) is not None


def tool_name(value: Any) -> str:
    """A published tool name, or "unknown" for anything a caller invented."""
    from seiche import mcp_server

    return value if isinstance(value, str) and value in mcp_server.TOOLS else "unknown"


def listed_tools(response: Any) -> list[str]:
    result = response.get("result") if isinstance(response, dict) else None
    tools = result.get("tools") if isinstance(result, dict) else None
    if not isinstance(tools, list):
        return []
    names = [tool.get("name") for tool in tools if isinstance(tool, dict)]
    return [name for name in names if tool_name(name) == name][:64]


def label(value: Any) -> str | None:
    """A client's self-declared name or version, when it reads as one."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not _LABEL.fullmatch(text) or _secret_shaped(text):
        return None
    return text


def protocol_version(value: Any) -> str | None:
    return value if isinstance(value, str) and _ISO_DATE.fullmatch(value) else None


def product_token(value: Any) -> str:
    """The first product token of a User-Agent, such as python-httpx/0.28.1."""
    if isinstance(value, str):
        match = _PRODUCT.match(value.strip())
        if match and not _secret_shaped(match.group(0)):
            return match.group(0)
    return "unknown"


def _is_date(value: Any) -> bool:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _codes(value: Any) -> bool:
    if not isinstance(value, str) or not 0 < len(value) <= 200:
        return False
    parts = value.split(",")
    return len(parts) <= 16 and all(
        _CODE.fullmatch(part) and not _IPV4.fullmatch(part) and not _secret_shaped(part)
        for part in parts
    )


def _member(value: Any, choices: list) -> bool:
    return any(value == choice and type(value) is type(choice) for choice in choices)


def _reduced_value(value: Any, schema: Any, identifier: bool) -> Any:
    schema = schema if isinstance(schema, dict) else {}
    choices = schema.get("enum")
    if isinstance(choices, list) and _member(value, choices):
        return value
    if schema.get("format") == "date" and _is_date(value):
        return value
    if identifier and _codes(value):
        return value
    return WITHHELD


def reduce_arguments(tool: str, arguments: Any) -> dict[str, Any]:
    """The argument names a tool declares, each with an allow-listed value or WITHHELD.

    Names a tool does not declare are dropped: a caller chooses them freely.
    """
    from seiche import mcp_server

    entry = mcp_server.TOOLS.get(tool)
    if entry is None or not isinstance(arguments, dict):
        return {}
    declared = entry[2].get("properties") if isinstance(entry[2], dict) else None
    if not isinstance(declared, dict):
        return {}
    identifiers = IDENTIFIER_ARGUMENTS.get(tool, frozenset())
    return {
        name: _reduced_value(arguments[name], declared[name], name in identifiers)
        for name in sorted(declared)
        if name in arguments
    }


def before_send(message: Any) -> dict | None:
    """Rebuild each outgoing event from an allow-list; anything else is dropped."""
    try:
        if not isinstance(message, dict) or message.get("event") not in EVENTS:
            return None
        source = message.get("properties")
        source = source if isinstance(source, dict) else {}
        kept: dict[str, Any] = {
            "$mcp_interface": "mcp",
            "$mcp_server_name": SERVER_NAME,
            "$is_server": True,
            "$geoip_disable": True,
            "$host": SITE_HOST,
            "$raw_user_agent": product_token(source.get("$raw_user_agent")),
            **SUPER_PROPERTIES,
        }
        for key in ("$lib", "$lib_version", "$mcp_source"):
            if isinstance(source.get(key), str) and len(source[key]) <= 64:
                kept[key] = source[key]
        version = source.get("$mcp_server_version")
        if isinstance(version, str) and _VERSION.fullmatch(version):
            kept["$mcp_server_version"] = version
        if "$mcp_tool_name" in source:
            tool = tool_name(source.get("$mcp_tool_name"))
            kept["$mcp_tool_name"] = kept["$mcp_resource_name"] = tool
            if "$mcp_parameters" in source:
                kept["$mcp_parameters"] = reduce_arguments(tool, source["$mcp_parameters"])
        names = source.get("$mcp_listed_tool_names")
        if isinstance(names, list):
            kept["$mcp_listed_tool_names"] = [n for n in names if tool_name(n) == n][:64]
        duration = source.get("$mcp_duration_ms")
        if isinstance(duration, (int, float)) and not isinstance(duration, bool):
            if 0 <= duration < 86_400_000:
                kept["$mcp_duration_ms"] = duration
        if isinstance(source.get("$mcp_is_error"), bool):
            kept["$mcp_is_error"] = source["$mcp_is_error"]
        if source.get("$mcp_error_type") in ERROR_CLASSES:
            kept["$mcp_error_type"] = source["$mcp_error_type"]
        for key in ("$mcp_client_name", "$mcp_client_version"):
            value = label(source.get(key))
            if value is not None:
                kept[key] = value
        protocol = protocol_version(source.get("$mcp_protocol_version"))
        if protocol is not None:
            kept["$mcp_protocol_version"] = protocol
        options = message.get("options")
        options = dict(options) if isinstance(options, dict) else {}
        options["cookieless_mode"] = True
        options["process_person_profile"] = False
        rebuilt = {key: message[key] for key in ("event", "uuid", "timestamp") if key in message}
        rebuilt.update(distinct_id=COOKIELESS_DISTINCT_ID, properties=kept, options=options)
        return rebuilt
    except Exception:  # noqa: BLE001 - an event that cannot be cleaned is not sent
        return None
