#!/usr/bin/env python3
"""Seiche Telegram bot — the US money-market plumbing desk in your chat.

Division of labor across the fleet: this bot watches the PLUMBING (dollar
funding stress: reserves, repo, the Fed's balance sheet); LiquiLens watches
the INSTITUTIONS. It serves the same public API the terminal runs on
(api.seiche.info) and never computes numbers of its own — every reply is
traceable to a served, sourced reading. Seiche is a free public good: no
paywall, no sign-in, voluntary support only.

Modes
  (no args)     long-poll command loop (systemd service)
  --letter      compose and send the daily letter to all subscribers
                (systemd timer, 11:30 UTC = pre-US-open)
  --tandem      labeled Seiche + LiquiLens check: message subscribers ONLY
                when either named read changes (systemd timer, 6h)
  --alert-scan  between-letter flip detector (systemd timer, ~30min): pings
                subscribers when the regime flips or the composite jumps;
                silence when nothing moved. Also accrues the bot's own daily
                gauge history (the sparkline record).
  --setup       register the bot name, command menu and descriptions with Telegram

Commands
  /start /stop     privately follow / unfollow the letter, alerts and news
  /privacy         what this bot stores and where questions travel
  /delete_me       delete this private chat's bot-owned records
  /now             the gauge right now: regime, composite, the Tell
  /snap            the forwardable card: meter, trend, next turn (monospace)
  /odds            forward event odds (Navigator, with its caveats out loud)
  /turns           the next calendar turn + crunch windows + auction desk
  /oil             Oil × Funding: spot, cash spreads, coupling, scenarios
  /estuary         FX/material pressure + holdout-tested Passage links
  /china           China macro evidence identities; metadata only, no values
  /analogs         historical analogs from the wreck ledger
  /proof           historical evidence status, misses included
  /letter          today's dispatch: title, summary, link
  /article         today's evidence-led editorial, full text on the site
  /institutions    the other desk: LiquiLens Failure Radar summary
  /tandem          labeled Seiche and LiquiLens reads (not a joint score)
  /ask <question>  desk assistant, grounded strictly in the live board
  /help            this list

Any plain text in a private chat (no slash) is treated as a question for
/ask — the desk answers, grounded in the live board. Inline mode: type
@seiche_desk_bot in ANY chat to drop the live gauge card there (enable
inline mode for the bot in BotFather once).

Following and unfollowing are private-chat only so one member cannot change a
shared room's deliveries. Read-only desk commands remain available in groups.

Tandem: both bots read each other's PUBLIC APIs and name each desk's
read from source — no shared state, no fused score, no trust in the
other's summary.

Stdlib only (urllib) so deployment is: copy file, set env, start unit.
Env: SEICHE_BOT_TOKEN (required) · SEICHE_API (default
https://api.seiche.info) · LIQUILENS_API (default
https://api.liquilens.in/api) · SEICHE_BOT_STATE (default
/var/lib/seiche-bot). Honesty rules carried over from the terminal: an API
that does not answer is said out loud; absence is not calm.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import http.client
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

TOKEN = os.environ.get("SEICHE_BOT_TOKEN", "")
API = os.environ.get("SEICHE_API", "https://api.seiche.info").rstrip("/")
LL_API = os.environ.get("LIQUILENS_API", "https://api.liquilens.in/api").rstrip("/")
UT_API = os.environ.get("UNDERTOW_API", "https://api.seiche.info/undertow").rstrip("/")
SITE = "https://seiche.info"
ARTICLE_FEED_URL = f"{SITE}/articles/feed.json"
MARKET_ATLAS_URL = f"{SITE}/markets/"
FOREX_ATLAS_URL = f"{MARKET_ATLAS_URL}forex/"
CAPITAL_MARKETS_ATLAS_URL = f"{MARKET_ATLAS_URL}capital-markets/"
MONEY_MARKETS_API_URL = f"{API}/api/v2/money-markets"
STATE_DIR = os.environ.get("SEICHE_BOT_STATE", "/var/lib/seiche-bot")
TG = f"https://api.telegram.org/bot{TOKEN}"

# The free Liquidity Lab channel (@LiquidityLabDesk). Empty = publishing off,
# which is how every offline test and every laptop run must behave: a timer
# that is only meant to DM subscribers should never accidentally publish.
#
# Public storefront (ad-facing only):
# 1. @LiquidityLabDesk — Seiche owns the one daily card
#    (fmt_channel_letter). Three named fail-closed lines: Seiche /
#    LiquiLens / Undertow. Move-only extras only. Hermes / Rissaga news
#    is news, not a second morning essay.
# 2. @LiquiLens_bot — Institution Desk.
# 3. @seiche_desk_bot — Dollar Funding Desk.
# 4. @undertow_LiquiLens_bot — exit cost.
# 5. @LiquidityCryptoDesk + @liquilens_crypto_bot — separate brand.
#    Cross-link only. Never dump into the Lab card or its keyboards.
#
# The owner reopened community discovery on 2026-09-27.
# @LiquidityLabTalk is the verified linked discussion group.
#
# Never on the Lab channel: Corporate, RealEcon, Palimpsest, Riptide,
# Crypto, creator-intel. Creator-intel is Lab/Demo UI when it lands; it
# must not get a fourth daily essay, a new bot, or influencer posts here.
# Headlines never become a score.
LAB_CHANNEL = os.environ.get("LAB_CHANNEL_ID", "")
LAB_LINK = "https://t.me/LiquidityLabDesk"
CRYPTO_CHANNEL = "https://t.me/LiquidityCryptoDesk"
CRYPTO_BOT = "https://t.me/liquilens_crypto_bot"
LAB_CHANNEL_ABOUT = 'One daily card: Seiche funding, LiquiLens banks, Undertow depth. Evidence stays fail-closed. /china: metadata only, 0 values. Charts and research tools in the bots. Discuss sources at @LiquidityLabTalk. Research only.'
LAB_CHANNEL_PIN = (
    "<b>Start here</b>\n\n"
    "This channel is one daily Liquidity Lab card: three "
    "independent lanes, fail-closed. Extra posts only when "
    "funding, banks, or exit cost actually move.\n\n"
    "Seiche (funding): @seiche_desk_bot\n"
    "LiquiLens (institutions): @LiquiLens_bot\n"
    "Undertow (exit cost): @undertow_LiquiLens_bot\n\n"
    "China macro evidence identities: /china in @seiche_desk_bot. "
    "Metadata only, 0 values, never in a score or gauge.\n\n"
    "Try /funding in Seiche, /review and /compare in LiquiLens, "
    "/workbench in Undertow. Discuss sources at @LiquidityLabTalk.\n\n"
    "Screens, not a joint score. "
    "Public data. Research only, not investment advice."
)
BOT_USERNAME = "seiche_desk_bot"
BOT_URL = f"https://t.me/{BOT_USERNAME}"
PRIVATE_SUBSCRIPTION_PROMPT = (
    "Subscriptions are private so one member cannot change a shared chat. "
    "Open Seiche in DM, then use /start or /stop."
)
PRIVATE_SUBSCRIPTION_KEYBOARD = [
    [{"text": "🔒 Open Seiche in DM", "url": BOT_URL}],
]

POLL_TIMEOUT = 50
MAX_JSON_RESPONSE_BYTES = 8 * 1024 * 1024

# The backend keys its /api/ask limiter on the client IP, and this bot reaches
# the backend over loopback, so every Telegram user shares one server-side
# bucket. These cap a single chat well under that shared ceiling. Nothing here
# gates who may ask: the desk stays free, only one chat's rate is bounded.
ASK_PER_CHAT_LIMIT = 6
ASK_PER_CHAT_WINDOW_S = 60
REF_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ACTIVATION_COMMANDS = frozenset({
    "/now", "/snap", "/ask", "/letter", "/tandem",
    "/atlas", "/funding", "/trend",
})
RETENTION_TRACK_DAYS = 30

ASK_BUSY = object()

FOOT = ("\n<i>Free public good: no paywall, no sign-in. Every number is on "
        "the board at seiche.info with sources, served evidence status, and "
        "eligibility flags.</i>")


# ---------------------------------------------------------------- plumbing --

# BEGIN SHARED RESEARCH CLIENT (backend/research_network.py in LiquiLens)

import json
import urllib.request
from urllib.parse import urlencode

RESEARCH_SCHEMA = "seiche.research-network.v1"
RESEARCH_URL = "https://api.seiche.info/api/v2/research-network"
RESEARCH_TOPICS = ("all", "china", "regions", "information_controls", "model_evaluations", "funding", "institutions", "liquidity", "global_data")
RESEARCH_INPUT_SCHEMA = {"type": "object", "properties": {
    "topic": {"type": "string", "enum": list(RESEARCH_TOPICS), "default": "all"},
    "offset": {"type": "integer", "minimum": 0, "maximum": 1000, "default": 0},
    "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 12},
}, "additionalProperties": False}
RESEARCH_MAX_BYTES = 2 * 1024 * 1024


class ResearchNoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_research_network(arguments: dict) -> dict:
    if not isinstance(arguments, dict) or set(arguments) - set(RESEARCH_INPUT_SCHEMA["properties"]):
        raise ValueError("only topic, offset and limit are accepted")
    query = {"topic": arguments.get("topic", "all"), "offset": arguments.get("offset", 0), "limit": arguments.get("limit", 12)}
    if (not isinstance(query["topic"], str) or query["topic"] not in RESEARCH_TOPICS
            or type(query["offset"]) is not int or not 0 <= query["offset"] <= 1000
            or type(query["limit"]) is not int or not 1 <= query["limit"] <= 25):
        raise ValueError("invalid research topic or pagination")
    try:
        request = urllib.request.Request(RESEARCH_URL + "?" + urlencode(query), headers={"Accept": "application/json", "User-Agent": "liquidity-lab-research-client/1"})
        with urllib.request.build_opener(ResearchNoRedirect).open(request, timeout=12) as response:
            raw = response.read(RESEARCH_MAX_BYTES + 1)
        if len(raw) > RESEARCH_MAX_BYTES:
            raise ValueError("research response exceeds byte budget")
        result = json.loads(raw)
        if (not isinstance(result, dict) or result.get("schema") != RESEARCH_SCHEMA
                or result.get("context_only") is not True or result.get("selection") != query
                or result.get("status") not in {"available", "stale", "unavailable"}
                or result.get("eligibility") != {"blend_into_score": False, "training": False, "execution": False}
                or not isinstance(result.get("datasets"), list) or len(result["datasets"]) > query["limit"]
                or any(not isinstance(row, dict) or row.get("values_included") is not False for row in result["datasets"])):
            raise ValueError("research contract mismatch")
        return result
    except (OSError, ValueError, TypeError, RecursionError):
        return {"schema": RESEARCH_SCHEMA, "status": "unavailable", "context_only": True,
                "selection": query, "datasets": [], "source": {"url": RESEARCH_URL},
                "reason": "The connected research service is unavailable or returned an incompatible contract.",
                "links": {"site": "https://seiche.info/#RESEARCH"},
                "eligibility": {"blend_into_score": False, "training": False, "execution": False}}
# END SHARED RESEARCH CLIENT

def fmt_research_network(payload: dict | None) -> str:
    if not isinstance(payload, dict) or payload.get("schema") != RESEARCH_SCHEMA or payload.get("status") == "unavailable":
        return 'Connected research is unavailable. <a href="https://seiche.info/#RESEARCH">Open the research desk</a> or inspect <a href="https://palimpsest.info/data.html">Palimpsest sources</a>.'
    lines = ["<b>Connected research</b>", "Palimpsest evidence → Seiche funding → institution and liquidity research", ""]
    for row in payload.get("datasets", [])[:5]:
        lines.append("• " + esc(str(row.get("title") or row.get("id") or "Dataset")[:180]) + ": " + esc(str(row.get("evidence_state") or "unknown")))
        lines.append("  Source observation: " + esc(str(row.get("observed_at") or "Unavailable")[:64]))
    topic = payload.get("selection", {}).get("topic", "all")
    if topic not in RESEARCH_TOPICS:
        topic = "all"
    lines.extend(["", "Catalog: " + esc(str(payload.get("status"))) + "; published " + esc(str(payload.get("source", {}).get("generated_at") or "Unavailable")[:64]),
        f'<a href="https://seiche.info/#RESEARCH/{topic}/0">Explore all matching evidence and next research steps</a>',
        "Source rights and missingness remain attached. Funding, institution risk and exit liquidity are separate readings."])
    return "\n".join(lines)



def _read_json_response(stream):
    """Parse one bounded response so a remote peer cannot exhaust memory."""
    raw = stream.read(MAX_JSON_RESPONSE_BYTES + 1)
    if len(raw) > MAX_JSON_RESPONSE_BYTES:
        raise ValueError("JSON response exceeds the byte limit")
    return json.loads(raw)


# Keep TCP/TLS setup separate from Telegram's intentional long-poll wait.
TG_CONNECT_TIMEOUT = 2.0


class _TelegramHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        read_timeout = self.timeout
        if read_timeout is socket._GLOBAL_DEFAULT_TIMEOUT:
            read_timeout = socket.getdefaulttimeout()
        self.timeout = (TG_CONNECT_TIMEOUT if read_timeout is None
                        else min(TG_CONNECT_TIMEOUT, read_timeout))
        try:
            # Retain stdlib address fallback and certificate/hostname checks.
            super().connect()
        finally:
            self.timeout = read_timeout
        if self.sock is not None:
            self.sock.settimeout(read_timeout)


class _TelegramHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, request):
        return self.do_open(_TelegramHTTPSConnection, request,
                            context=self._context)


# This opener affects Telegram only; product API transports stay independent.
_TELEGRAM_OPENER = urllib.request.build_opener(_TelegramHTTPSHandler())


def tg_call(method: str, payload: dict) -> dict | None:
    req = urllib.request.Request(
        f"{TG}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with _TELEGRAM_OPENER.open(req, timeout=POLL_TIMEOUT + 10) as r:
            return _read_json_response(r)
    except urllib.error.HTTPError as exc:
        # Telegram answers errors with a JSON body (error_code/description);
        # surface it so callers can react (403 blocked → prune, 400 → retry
        # without parse_mode) instead of losing the distinction.
        try:
            body = _read_json_response(exc)
        except Exception:
            body = {"ok": False, "error_code": exc.code}
        print(f"tg {method} failed: {exc.code} "
              f"{body.get('description', '')}", file=sys.stderr)
        return body
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"tg {method} failed: {exc}", file=sys.stderr)
        return None


def send(chat_id: int, text: str, keyboard: list | None = None, *,
         _return_first: bool = False) -> dict | None:
    """Send, chunked at line seams (Telegram caps at 4096 and HTML must never
    be cut mid-tag). Returns the last Telegram reply so timer loops can spot
    blocked chats (error_code 403) and prune them, unless a channel publisher
    explicitly needs the first post's message ID."""
    res = None
    first_res = None
    first_seen = False
    all_ok = True
    while text:
        cut = len(text)
        if cut > 4000:
            nl = text.rfind("\n", 1, 4000)
            cut = nl if nl > 0 else 4000
        chunk, text = text[:cut], text[cut:].lstrip("\n")
        payload = {"chat_id": chat_id, "text": chunk, "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if keyboard and not text:   # keyboard rides the last chunk
            payload["reply_markup"] = {"inline_keyboard": keyboard}
        res = tg_call("sendMessage", payload)
        if isinstance(res, dict) and not res.get("ok") \
                and res.get("error_code") == 429:
            # rate-limited: honor retry_after (capped) and retry once
            wait = (res.get("parameters") or {}).get("retry_after") or 3
            time.sleep(min(float(wait), 30.0))
            res = tg_call("sendMessage", payload)
        if isinstance(res, dict) and not res.get("ok") \
                and res.get("error_code") == 400:
            # HTML Telegram refuses to parse: deliver the words anyway
            res = tg_call("sendMessage",
                          {k: v for k, v in payload.items() if k != "parse_mode"})
        if not first_seen:
            first_res, first_seen = res, True
        all_ok = all_ok and isinstance(res, dict) and res.get("ok") is True
    return (first_res if all_ok else None) if _return_first else res


def _send_all(subs: dict, text: str, keyboard: list | None = None) -> int:
    """Deliver to every subscriber, prune chats that blocked the bot, and
    return how many deliveries actually succeeded."""
    gone, delivered = [], 0
    for chat_id in list(subs):
        res = send(int(chat_id), text, keyboard)
        if isinstance(res, dict) and res.get("ok"):
            delivered += 1
        elif isinstance(res, dict) and res.get("error_code") == 403:
            gone.append(chat_id)
        time.sleep(0.05)   # stay far under Telegram's broadcast ceiling
    if gone:
        fresh = load_state("subscribers.json", {})
        for chat_id in gone:
            fresh.pop(str(chat_id), None)
        save_state("subscribers.json", fresh)
        print(f"pruned {len(gone)} blocked subscriber(s)")
    return delivered


def _channel_message_id(res: object) -> int | None:
    if not isinstance(res, dict) or res.get("ok") is not True:
        return None
    result = res.get("result")
    message_id = result.get("message_id") if isinstance(result, dict) else None
    if (not isinstance(message_id, int) or isinstance(message_id, bool)
            or message_id <= 0):
        return None
    return message_id


def _discussion_keyboard(keyboard: list | None,
                         message_id: int | None) -> list | None:
    if (not isinstance(message_id, int) or isinstance(message_id, bool)
            or message_id <= 0):
        return keyboard
    return [*(keyboard or []), [{
        "text": "💬 Discuss this post",
        "url": f"{LAB_LINK.rstrip('/')}/{message_id}",
    }]]


def _follow_keyboard(ref: str) -> list:
    desk_url = f"{BOT_URL}?start={urllib.parse.quote(ref, safe='')}"
    return [[{"text": "📨 Follow: next Seiche letter", "url": desk_url}]]


def lab_card_keyboard(ref: str = "lab_letter") -> list:
    """Three doors under the daily card. Not a fused score."""
    q = urllib.parse.quote(ref, safe='')
    return [
        [{"text": "🌊 Seiche", "url": f"{BOT_URL}?start={q}"}],
        [{"text": "🏦 LiquiLens",
          "url": f"https://t.me/LiquiLens_bot?start={q}"},
         {"text": "🌊 Undertow",
          "url": f"https://t.me/undertow_LiquiLens_bot?start={q}"}],
        [{"text": "Discuss the evidence", "url": "https://t.me/LiquidityLabTalk"}],
    ]


def post_channel(text: str, ref: str, keyboard: list | None = None) -> int | None:
    """Publish a read to the free Liquidity Lab channel.

    `ref` rides the desk deep link as `?start=<ref>`, so `record_lead` can
    attribute every arrival to the exact post type that earned it. That is the
    only way the channel's worth is measurable rather than believed.

    Never raises and never blocks the caller: publishing is strictly additive
    to the subscriber DMs, so a channel outage must not cost anyone their
    letter.
    """
    if not LAB_CHANNEL:
        return None
    desk_url = f"{BOT_URL}?start={urllib.parse.quote(ref, safe='')}"
    body = text + (
        f"\n\n<i>Want the next funding-stress turn before the US open? "
        f"Follow Seiche for one 11:30 UTC letter plus material state-change "
        f"alerts; /stop any time: {desk_url}</i>"
    )
    keyboard = keyboard if keyboard is not None else _follow_keyboard(ref)
    try:
        res = send(int(LAB_CHANNEL), body, keyboard, _return_first=True)
    except Exception as exc:                      # noqa: BLE001 - see docstring
        print(f"channel post failed: {exc}", file=sys.stderr)
        return None
    message_id = _channel_message_id(res)
    if message_id is None:
        print(f"channel post rejected: {res}", file=sys.stderr)
    return message_id


def set_channel_profile() -> None:
    """Rewrite the public About and pin a start-here post. Admin only."""
    if not LAB_CHANNEL:
        raise SystemExit("LAB_CHANNEL_ID is empty; refusing to edit a channel")
    if len(LAB_CHANNEL_ABOUT) > 255:
        raise SystemExit("LAB_CHANNEL_ABOUT exceeds Telegram's 255-character About")
    about = tg_call("setChatDescription", {
        "chat_id": int(LAB_CHANNEL),
        "description": LAB_CHANNEL_ABOUT,
    })
    if not isinstance(about, dict) or not about.get("ok"):
        raise SystemExit(f"setChatDescription failed: {about}")
    message_id = post_channel(LAB_CHANNEL_PIN, "lab_start")
    if message_id is None:
        raise SystemExit("start-here post was not accepted")
    pinned = tg_call("pinChatMessage", {
        "chat_id": int(LAB_CHANNEL),
        "message_id": message_id,
        "disable_notification": True,
    })
    if not isinstance(pinned, dict) or not pinned.get("ok"):
        raise SystemExit(f"pinChatMessage failed: {pinned}")
    print(f"channel profile updated; pinned message_id={message_id}")


def _get_json(url: str, timeout: int = 25,
              tries: int = 2) -> dict | list | object | None:
    # Explicit User-Agent: some edges 403 Python's default one.
    req = urllib.request.Request(url, headers={"User-Agent": "seiche-bot"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return _read_json_response(r)
        except urllib.error.HTTPError as exc:
            # HTTPError subclasses URLError, so this arm has to come first or
            # the one below swallows the status code. A 429 is the backend's
            # shared limiter refusing, not an outage, and retrying it spends
            # the bucket the 429 exists to protect.
            if exc.code == 429:
                return ASK_BUSY
            if attempt == tries - 1:
                print(f"GET {url} failed: {exc.code}", file=sys.stderr)
            else:
                time.sleep(1.5)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            if attempt == tries - 1:
                print(f"GET {url} failed: {exc}", file=sys.stderr)
            else:
                time.sleep(1.5)
    return None


def board_get(url: str):
    """Any board read. Only /ask can act on the ASK_BUSY sentinel, so every
    other caller gets the plain "did not answer" None its formatter expects."""
    res = _get_json(url)
    return None if res is ASK_BUSY else res


def api_get(path: str):
    return board_get(f"{API}{path}")


def ask_desk(question: str):
    """Ask the desk assistant, keeping a 429 distinguishable from an outage.

    Returns the parsed answer, ASK_BUSY when the backend limiter refused, or
    None on a real failure. tries=1 because a retry on 429 spends the shared
    bucket the 429 is protecting.
    """
    url = f"{API}/api/ask?q={urllib.parse.quote(question[:600])}"
    return _get_json(url, timeout=60, tries=1)


def ll_get(path: str):
    """The other desk: LiquiLens's public institutions API, read verbatim."""
    return board_get(f"{LL_API}{path}")


def ut_get(path: str):
    """Exit-cost desk: Undertow's public board, read verbatim and fail-closed."""
    return board_get(f"{UT_API}{path}")


def _state_path(name: str) -> str:
    os.makedirs(STATE_DIR, exist_ok=True)
    return os.path.join(STATE_DIR, name)


def load_state(name: str, default):
    try:
        with open(_state_path(name), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


def save_state(name: str, value) -> None:
    """Replace one state file atomically and durably.

    The JSON goes to a unique temporary file beside the target, is flushed
    and fsynced, then renamed over it, so a reader sees the old file or the
    new one and never a truncated one. A failed write (ENOSPC, for example)
    removes its temporary file and re-raises with the previous file intact.
    The file is created as open(path, "w") would create it, so the unit's
    UMask and any default ACL apply unchanged.
    """
    target = _state_path(name)
    directory, base = os.path.split(target)
    tmp = os.path.join(
        directory, f".{base}.{os.getpid()}.{os.urandom(4).hex()}.tmp")
    descriptor = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as fh:
            json.dump(value, fh)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_OFFSET_SAVE_FAILURES = 0


def save_offset(offset: int) -> bool:
    """Persist the poll offset; a failed write is logged and retried next cycle.

    The in-memory offset still confirms every handled update on the next
    getUpdates call, so a missed save loses nothing while the process lives.
    Raising here instead took the whole bot down for as long as the disk
    stayed full (the 2026-10-31 ENOSPC crash loop).
    """
    global _OFFSET_SAVE_FAILURES
    try:
        save_state("offset.json", offset)
    except OSError as exc:
        _OFFSET_SAVE_FAILURES += 1
        if _OFFSET_SAVE_FAILURES == 1 or _OFFSET_SAVE_FAILURES % 60 == 0:
            print(f"offset save failed ({_OFFSET_SAVE_FAILURES} in a row): "
                  f"{exc}; keeping offset {offset} in memory and retrying "
                  "next cycle", file=sys.stderr)
        return False
    if _OFFSET_SAVE_FAILURES:
        print(f"offset save recovered after {_OFFSET_SAVE_FAILURES} failed "
              "attempt(s)", file=sys.stderr)
        _OFFSET_SAVE_FAILURES = 0
    return True


def append_event(name: str, value: dict) -> None:
    """Append one private state event without loosening its file mode."""
    path = _state_path(name)
    flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY
    fd = os.open(path, flags, 0o600)
    try:
        line = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
        os.write(fd, line.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None = None) -> str:
    return (value or utcnow()).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )


def _actor_hash(chat_id: int | str) -> str:
    """Pseudonymise actors in analytics while subscriptions remain usable."""
    key = (TOKEN or "seiche-bot-unconfigured").encode("utf-8")
    return hmac.new(
        key, str(chat_id).encode("utf-8"), hashlib.sha256
    ).hexdigest()[:16]


def growth_event(event: str, chat_id: int, **fields: object) -> None:
    clean = {
        key: str(value)[:80]
        for key, value in fields.items()
        if value not in (None, "")
    }
    append_event(
        "events.jsonl",
        {"ts": _iso(), "event": event, "actor": _actor_hash(chat_id), **clean},
    )


def _persist_ask_rate(kept) -> None:
    """Write the window back, but never let a disk fault swallow a reply.

    load_state already treats an unreadable file as empty, but save_state
    raises OSError, and ask_quota runs BEFORE the answer is sent, inside
    poll_loop's broad per-update except. Unguarded, an unwritable state dir
    turned "the disk is full" into "the desk is silently ignoring you" on this
    bot's busiest path, which is the fleet's second silent-death shape.

    A rate limiter is not worth a dropped answer. On a write fault the throttle
    degrades to allowing the call and says so loudly in the journal: fail
    visible, never fail closed.
    """
    try:
        save_state("ask_rate.json", kept)
    except OSError as exc:
        print(f"ask_quota: cannot persist the rate window ({exc}); "
              f"serving this call unthrottled", file=sys.stderr)


def ask_quota(chat_id: int, now: float | None = None) -> tuple[bool, int]:
    """Per-chat sliding window over /ask. Returns (allowed, retry_after_s).

    Records the hit only when it is allowed, so a refused chat does not push
    its own window forward and lock itself out indefinitely.
    """
    now = time.time() if now is None else now
    state = load_state("ask_rate.json", {})
    if not isinstance(state, dict):
        state = {}
    kept = {}
    for chat, stamps in state.items():
        if not isinstance(stamps, list):
            continue
        live = [t for t in stamps
                if isinstance(t, (int, float)) and 0 <= now - t < ASK_PER_CHAT_WINDOW_S]
        if live:
            kept[chat] = live
    key = str(chat_id)
    hits = kept.get(key, [])
    if len(hits) >= ASK_PER_CHAT_LIMIT:
        retry = max(1, int(ASK_PER_CHAT_WINDOW_S - (now - min(hits))) + 1)
        _persist_ask_rate(kept)
        return False, retry
    hits.append(now)
    kept[key] = hits
    _persist_ask_rate(kept)
    return True, 0


def fmt_ask_throttled(retry_after: int) -> str:
    return (f"You have sent {ASK_PER_CHAT_LIMIT} questions in the last minute, "
            f"which is this chat's own limit. Try again in {retry_after}s.\n\n"
            "This is a per-user pace limit, not an outage: the desk is up and "
            "the board is live. It exists so one chat cannot take the "
            "assistant away from everyone else.\n\n"
            "/now, /odds, /turns, /oil, /estuary, /analogs and /proof are not "
            "rate limited and "
            "answer straight from the board." + FOOT)


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def pct(x, digits: int = 0) -> str:
    try:
        return f"{float(x) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "n/a"


def num(x, digits: int = 1, *, signed: bool = False,
        prefix: str = "", suffix: str = "") -> str:
    """Format a served number without ever leaking ``None`` into a reply."""
    try:
        value = float(x)
    except (TypeError, ValueError):
        return "n/a"
    body = f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"
    return f"{prefix}{body}{suffix}"


# ------------------------------------------------------- history + sparks ---
SPARK_CHARS = "▁▂▃▄▅▆▇█"


def spark(values: list) -> str:
    """Unicode sparkline. Empty/one-point series -> ''. Pure."""
    vals = [v for v in values if isinstance(v, (int, float))]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return SPARK_CHARS[3] * len(vals)
    return "".join(SPARK_CHARS[round((v - lo) / (hi - lo) * 7)] for v in vals)


def gauge_history_append(gauge: dict | None) -> None:
    """Accrue the bot's own daily as-seen gauge record (the Undertow
    pattern): one {index, regime, tell} per UTC day, capped at 120 days.
    The bot never computes a number — this is the served gauge, replayed."""
    if not gauge or gauge.get("index") is None:
        return
    hist = load_state("gauge_history.json", {})
    day = datetime.now(timezone.utc).date().isoformat()
    hist[day] = {"index": gauge.get("index"), "regime": gauge.get("regime"),
                 "tell": gauge.get("tell")}
    for k in sorted(hist)[:-120]:
        hist.pop(k, None)
    save_state("gauge_history.json", hist)


def gauge_spark(days: int = 30) -> str:
    hist = load_state("gauge_history.json", {})
    keys = sorted(hist)[-days:]
    return spark([(hist[k] or {}).get("index") for k in keys])


def meter(x, width: int = 20) -> str:
    """A 0..100 reading as a monospace bar. Pure."""
    try:
        filled = max(0, min(width, round(float(x) / 100 * width)))
    except (TypeError, ValueError):
        return "?" * width
    return "█" * filled + "░" * (width - filled)


# ------------------------------------------------------------- image card --
# /snap ships as a rendered card when Pillow is present (the box installs
# python3-pil); the monospace text card remains the universal fallback, so
# the stdlib-only deployment story survives — Pillow only ever adds.

CARD_W, CARD_H = 1200, 628
REGIME_RGB = {"CALM": (124, 205, 180), "EROSION": (221, 179, 118),
              "STRAIN": (229, 154, 122), "STRESS": (239, 128, 120)}


def _card_font(size: int):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
              "/System/Library/Fonts/Monaco.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_snap_card(gauge: dict | None) -> bytes | None:
    """The abyss card: standing blurple waves on black whose chop scales
    with the live composite, the reading painted on top, the bot's accrued
    30-day history as a glowing polyline. None without Pillow/data."""
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return None
    import io
    import math
    if not gauge or gauge.get("index") is None:
        return None
    idx = float(gauge["index"])
    regime = str(gauge.get("regime") or "?")
    stress = max(0.0, min(1.0, idx / 100))
    rc = REGIME_RGB.get(regime, (156, 143, 232))

    img = Image.new("RGB", (CARD_W, CARD_H))
    px = img.load()
    for y in range(CARD_H):
        t = y / (CARD_H - 1)
        row = (round(10 * t), round(11 * t), round(5 + 21 * t))
        for x in range(CARD_W):
            px[x, y] = row
    img = img.convert("RGBA")

    # the basin: wave amplitude and frequency rise with the composite
    for k, col in enumerate(((69, 60, 114), (128, 113, 204), (156, 143, 232))):
        amp = (12 + 9 * k) * (0.6 + stress)
        yb = int(CARD_H * 0.86) - k * 30
        pts = [(x, yb + amp * math.sin(x / CARD_W * math.tau
                                       * (1.2 + 0.4 * k + stress) + k * 1.3))
               for x in range(0, CARD_W + 6, 6)]
        glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).line(pts, fill=col + (80,), width=10)
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6)))
        ImageDraw.Draw(img).line(pts, fill=col + (230,), width=3)

    d = ImageDraw.Draw(img)
    ink, dim, faint = (237, 238, 244), (154, 160, 182), (120, 127, 149)
    accent = (156, 143, 232)
    f_h, f_big = _card_font(30), _card_font(124)
    f_m, f_s = _card_font(26), _card_font(21)

    d.text((60, 46), "SEICHE", font=f_h, fill=accent)
    d.text((228, 46), "· US FUNDING STRESS", font=f_h, fill=dim)
    d.text((CARD_W - 60, 50), str(gauge.get("generated_at", ""))[:10],
           font=f_m, fill=faint, anchor="ra")

    d.text((56, 120), f"{idx:.0f}", font=f_big, fill=ink)
    bx = 70 + d.textlength(f"{idx:.0f}", font=f_big)
    # regime chip: translucent tint composited (ImageDraw alone would stamp
    # the alpha instead of blending), label in the regime colour on top
    tw = int(d.textlength(regime, font=f_h))
    chip_box = (bx + 24, 196, bx + 24 + tw + 44, 250)
    chip = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(chip).rounded_rectangle(chip_box, radius=12,
                                           fill=rc + (38,),
                                           outline=rc + (255,), width=2)
    img.alpha_composite(chip)
    d = ImageDraw.Draw(img)
    d.text((chip_box[0] + 22, chip_box[1] + 10), regime, font=f_h, fill=rc)

    # meter
    mw = 460
    d.rounded_rectangle((60, 292, 60 + mw, 306), radius=7, fill=(30, 32, 48, 255))
    d.rounded_rectangle((60, 292, 60 + int(mw * stress), 306), radius=7,
                        fill=rc + (255,))
    tell = gauge.get("tell")
    y = 336
    if isinstance(tell, (int, float)):
        lead = "plumbing leads price" if tell > 0 else "price leads plumbing"
        d.text((60, y), f"tell {tell:+.0f} · {lead}", font=f_m, fill=dim)
        y += 40
    nt = gauge.get("next_turn") or {}
    if nt.get("date"):
        bits = [f"next turn {nt['date']}"]
        if nt.get("forecast_bp") is not None:
            bits.append(f"{nt.get('forecast_bp')}bp")
        if nt.get("severity") is not None:
            bits.append(f"severity {nt.get('severity')}/5")
        d.text((60, y), " · ".join(bits), font=f_m, fill=dim)
        y += 40
    for w in (gauge.get("crunch_windows") or [])[:1]:
        d.text((60, y), f"crunch {w.get('date')}: "
                        f"{str(w.get('reason', ''))[:52]}", font=f_s, fill=faint)

    # the 30-day history as a glowing polyline (the bot's own accrued record)
    hist = load_state("gauge_history.json", {})
    vals = [(hist[k] or {}).get("index") for k in sorted(hist)[-30:]]
    vals = [v for v in vals if isinstance(v, (int, float))]
    if len(vals) >= 2:
        x0, x1, y0, y1 = 720, CARD_W - 60, 200, 330
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or 1
        pts = [(x0 + i * (x1 - x0) / (len(vals) - 1),
                y1 - (v - lo) / span * (y1 - y0)) for i, v in enumerate(vals)]
        glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).line(pts, fill=accent + (90,), width=9)
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)))
        d = ImageDraw.Draw(img)
        d.line(pts, fill=accent + (255,), width=3)
        d.text((x0, y1 + 16), f"composite · last {len(vals)} days",
               font=f_s, fill=faint)

    d.text((60, CARD_H - 52), "free public good · seiche.info",
           font=f_s, fill=faint)
    d.text((CARD_W - 60, CARD_H - 52), "construction-PIT diagnostic · misses included",
           font=f_s, fill=faint, anchor="ra")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def send_photo(chat_id: int, png: bytes, caption: str,
               keyboard: list | None = None) -> bool:
    """sendPhoto via stdlib multipart. False on failure — callers fall
    back to the text card."""
    boundary = "----seichecard" + os.urandom(12).hex()
    fields = {"chat_id": str(chat_id), "caption": caption[:1024],
              "parse_mode": "HTML"}
    if keyboard:
        fields["reply_markup"] = json.dumps({"inline_keyboard": keyboard})
    body = b""
    for k, v in fields.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                 f'name="{k}"\r\n\r\n{v}\r\n').encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; "
             f'name="photo"; filename="seiche.png"\r\n'
             "Content-Type: image/png\r\n\r\n").encode() + png + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{TG}/sendPhoto", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with _TELEGRAM_OPENER.open(req, timeout=60) as r:
            response = _read_json_response(r)
            return isinstance(response, dict) and bool(response.get("ok"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"sendPhoto failed: {exc}", file=sys.stderr)
        return False


# -------------------------------------------------------------- formatters --
REGIME_ICON = {"CALM": "🟢", "EROSION": "🟡", "STRAIN": "🟠"}


def _regime_icon(regime) -> str:
    return REGIME_ICON.get(str(regime or "").upper(), "🔴")


def fmt_now(gauge: dict | None, pub: dict | None) -> str:
    if not gauge:
        return ("The board did not answer, absence is not calm; the gauge "
                f"is at {SITE}.")
    idx = gauge.get("index")
    head = (f"Regime: <b>{esc(gauge.get('regime'))}</b> · composite "
            f"<b>{'?' if idx is None else idx}</b>/100")
    if gauge.get("coverage_pct") is not None:
        head += f" · coverage {gauge.get('coverage_pct')}%"
    lines = [f"{_regime_icon(gauge.get('regime'))} <b>US funding stress, right now</b>",
             "",
             head]
    line = ((pub or {}).get("conclusion") or {}).get("line")
    if line:
        lines.append(esc(line))   # already carries the Tell reading
    else:
        tell = gauge.get("tell")
        if isinstance(tell, (int, float)):
            reading = ((pub or {}).get("conclusion") or {}).get("tell_reading") or (
                "plumbing leads price" if tell > 0 else "price leads plumbing")
            lines.append(f"The Tell: {tell:+.0f}, {esc(reading)}.")
    trend = gauge_spark()
    if trend:
        lines.append(f"30d composite: <code>{trend}</code>")
    nt = gauge.get("next_turn") or {}
    if nt.get("date"):
        lines.append(f"\nNext turn: <b>{esc(nt['date'])}</b> "
                     f"({esc(nt.get('mode', '').replace('_', ' '))}): forecast "
                     f"{nt.get('forecast_bp')}bp, severity {nt.get('severity')}/5")
    for w in (gauge.get("crunch_windows") or [])[:2]:
        lines.append(f"⚠ {esc(w.get('date'))}: {esc(w.get('reason'))}")
    return "\n".join(lines) + FOOT


def fmt_snap(gauge: dict | None, pub: dict | None) -> str:
    """The forwardable card: the whole desk in one monospace block that
    survives any chat theme. Pure over the served gauge (+ the bot's own
    accrued daily history for the trend row)."""
    if not gauge:
        return ("The board did not answer, absence is not calm; the gauge "
                f"is at {SITE}.")
    idx = gauge.get("index")
    regime = str(gauge.get("regime") or "?")
    rows = [f"SEICHE  US funding stress   {esc(gauge.get('generated_at', '')[:10])}",
            "",
            f"{meter(idx)}  {'?' if idx is None else idx}/100  {esc(regime)}"]
    trend = gauge_spark()
    if trend:
        rows.append(f"{trend}  30d")
    tell = gauge.get("tell")
    if isinstance(tell, (int, float)):
        rows.append(f"tell {tell:+.0f}  "
                    + ("plumbing leads price" if tell > 0 else "price leads plumbing"))
    nt = gauge.get("next_turn") or {}
    if nt.get("date"):
        bits = [f"next turn {esc(nt['date'])}"]
        if nt.get("forecast_bp") is not None:
            bits.append(f"{nt['forecast_bp']}bp")
        if nt.get("severity") is not None:
            bits.append(f"sev {nt['severity']}/5")
        rows.append("  ".join(bits))
    for w in (gauge.get("crunch_windows") or [])[:1]:
        rows.append(f"crunch {esc(w.get('date'))}")
    proof = (pub or {}).get("proof") or {}
    if proof.get("n_events"):
        evidence = _proof_evidence(pub)
        rows.append(f"historical recall {pct(proof.get('recall'))} over "
                    f"{proof.get('n_events')} events")
        rows.append(f"status {evidence.get('status')} · "
                    f"validated eligible {_eligibility(evidence.get('validated_backtest_eligible'))}")
    body = "<pre>" + "\n".join(rows) + "</pre>"
    return (f"{_regime_icon(regime)} {body}\n"
            f"Free public good: {SITE} · forward this card to a desk that "
            "watches money markets.")


def fmt_odds(overview: dict | None) -> str:
    nav = (overview or {}).get("navigator") or {}
    if not nav.get("ok"):
        return "The Navigator did not answer, try again shortly."
    lines = [f"🎲 <b>Forward event odds</b>: as of {esc(nav.get('asof'))}",
             "",
             f"P(funding event, next 5 business days): "
             f"<b>{pct(nav.get('p_event_5bd'))}</b>"]
    if nav.get("rationale"):
        lines.append(f"\n{esc(nav['rationale'])}")
    for c in (nav.get("caveats") or [])[:2]:
        lines.append(f"\n<i>Caveat, said out loud: {esc(c)}</i>")
    lines.append(f"<i>Method: {esc(nav.get('method', 'n/a'))}</i>")
    return "\n".join(lines) + FOOT


def fmt_turns(gauge: dict | None, overview: dict | None) -> str:
    if not gauge and not overview:
        return "The board did not answer, absence is not calm."
    lines = ["📅 <b>The calendar desk</b>", ""]
    nt = (gauge or {}).get("next_turn") or {}
    if nt.get("date"):
        band = nt.get("band_bp") or [None, None]
        lines.append(f"Next turn <b>{esc(nt['date'])}</b> "
                     f"({esc(nt.get('mode', '').replace('_', ' '))}): forecast "
                     f"{nt.get('forecast_bp')}bp in [{band[0]}, {band[1]}] · "
                     f"severity {nt.get('severity')}/5")
    for w in ((gauge or {}).get("crunch_windows") or [])[:3]:
        lines.append(f"⚠ {esc(w.get('date'))}: {esc(w.get('reason'))} "
                     f"(forecast reserves ${w.get('forecast_reserves_b')}B, "
                     f"worst case ${w.get('worst_case_b')}B)")
    cal = (overview or {}).get("calendar") or {}
    fomc = cal.get("fomc_next_90d") or []
    if fomc:
        lines.append("\nFOMC: " + " · ".join(
            f"{esc(f.get('date'))} ({f.get('days_until')}d)" for f in fomc[:3]))
    setts = cal.get("upcoming_settlements") or []
    if setts:
        lines.append("Auction settlements: " + " · ".join(
            f"{esc(s.get('date'))} ${s.get('amount_b')}B" for s in setts[:3]))
    tax = cal.get("corporate_tax_next_90d") or []
    if tax:
        lines.append("Corporate tax dates: " + " · ".join(
            f"{esc(t.get('date'))} ({t.get('days_until')}d)" for t in tax[:2]))
    return "\n".join(lines) + FOOT


def fmt_oil(payload: dict | None) -> str:
    """Oil × Funding, with observations and scenario claims kept separate."""
    if not payload:
        return "The Oil × Funding desk did not answer, absence is not calm."
    if payload.get("ok") is False:
        return ("The Oil × Funding desk has no current reading: "
                f"{esc(payload.get('reason', 'unknown reason'))}.")

    oil = payload.get("oil") or {}
    wti = oil.get("wti") or {}
    brent = oil.get("brent") or {}
    funding = payload.get("funding") or {}
    cp_nf = funding.get("cp_nonfinancial") or {}
    cp_fin = funding.get("cp_financial") or {}
    sofr = funding.get("sofr_iorb") or {}
    lines = [f"🛢 <b>Oil × Funding</b>: as of {esc(payload.get('as_of', '?'))}", ""]

    if wti.get("price_usd_per_bbl") is not None:
        lines.append(
            f"WTI <b>{num(wti.get('price_usd_per_bbl'), 2, prefix='$')}</b>/bbl"
            f" · 5d {num(wti.get('change_5d_usd'), 2, signed=True, prefix='$')}"
            f" · 20d {num(wti.get('change_20d_pct'), 1, signed=True, suffix='%')}"
        )
    if brent.get("price_usd_per_bbl") is not None:
        lines.append(
            f"Brent <b>{num(brent.get('price_usd_per_bbl'), 2, prefix='$')}</b>/bbl"
            f" · 5d {num(brent.get('change_5d_usd'), 2, signed=True, prefix='$')}"
        )

    lines.extend([
        "\n<b>Funding already priced</b>",
        f"Nonfinancial CP−bill: <b>{num(cp_nf.get('spread_bp'), 1, suffix='bp')}</b>"
        f" · 20d {num(cp_nf.get('change_20d_bp'), 1, signed=True, suffix='bp')}",
        f"Financial CP−bill: {num(cp_fin.get('spread_bp'), 1, suffix='bp')}"
        f" · 20d {num(cp_fin.get('change_20d_bp'), 1, signed=True, suffix='bp')}",
        f"SOFR−IORB: {num(sofr.get('spread_bp'), 1, suffix='bp')}"
        f" · 20d {num(sofr.get('change_20d_bp'), 1, signed=True, suffix='bp')}",
    ])

    fit = ((payload.get("coupling") or {}).get("fit") or {})
    if fit.get("n"):
        lines.append(
            "\n5d WTI Δ vs nonfinancial CP-spread Δ: "
            f"r <b>{num(fit.get('correlation'), 2, signed=True)}</b> · "
            f"slope {num(fit.get('slope_bp_per_usd'), 2, signed=True, suffix='bp/$')} "
            f"(n={fit.get('n')})."
        )
    inr = ((payload.get("india") or {}).get("inr") or {})
    if inr.get("per_usd") is not None:
        lines.append(
            f"USD/INR {num(inr.get('per_usd'), 2)} · "
            f"20d {num(inr.get('change_20d_pct'), 1, signed=True, suffix='%')}."
        )

    ballast = payload.get("ballast") or {}
    if ballast.get("ok"):
        headline = ballast.get("headline") or {}
        dominant = headline.get("dominant_channel") or {}
        lines.append(
            "\n⚓ <b>Ballast futures-cash ledger</b> · "
            f"{esc(headline.get('state', 'CANNOT ASSESS'))} · "
            f"worst commodity p{num(headline.get('worst_channel_percentile'), 1)}"
        )
        if dominant.get("label"):
            lines.append(f"Dominant: {esc(dominant.get('label'))}.")
        for contract in (ballast.get("contracts") or [])[:2]:
            cash = contract.get("cash_transfer_scale") or {}
            gross = cash.get("gross_mark_displacement_usd")
            gross_b = float(gross) / 1e9 if gross is not None else None
            pos = contract.get("positioning") or {}
            lines.append(
                f"{esc(contract.get('key', '?'))}: "
                f"<b>{num(gross_b, 2, prefix='$', suffix='bn')}</b> gross proxy"
                f" · top-4 paying side {num(pos.get('top4_paying_side_pct'), 1, suffix='%')}"
            )
    elif ballast:
        lines.append(
            "\n⚓ Ballast unavailable: "
            f"{esc(ballast.get('reason', 'insufficient aligned public history'))}."
        )

    structure = payload.get("market_structure") or {}
    if structure.get("ok"):
        cushing = structure.get("cushing") or {}
        cushing_live = cushing.get("live") or {}
        lines.append("\n🏗 <b>Oil market structure</b>")
        if cushing_live.get("stocks_m_bbl") is not None:
            lines.append(
                f"Cushing <b>{num(cushing_live.get('stocks_m_bbl'), 1, suffix='m bbl')}</b>"
                f" · {num(cushing_live.get('fill_of_last_working_capacity_pct'), 1, suffix='%')} "
                f"of last working capacity ({esc(cushing.get('capacity_asof', '?'))})"
                f" · {num(cushing_live.get('buffer_to_20m_reference_m_bbl'), 1, signed=True, suffix='m')} "
                "vs 20m reference."
            )
        spread = structure.get("brent_wti_spread") or {}
        if spread.get("brent_minus_wti_usd_per_bbl") is not None:
            lines.append(
                "Brent−WTI "
                f"<b>{num(spread.get('brent_minus_wti_usd_per_bbl'), 2, signed=True)} "
                "USD/bbl</b>"
                f" · 5-observation average "
                f"{num(spread.get('average_5d_usd_per_bbl'), 2, signed=True)}."
            )
        benchmarks = structure.get("benchmark_architecture") or []
        benchmark_bits = [
            f"{esc(row.get('benchmark', '?'))}: {esc(row.get('settlement', '?'))}"
            for row in benchmarks[:2]
            if isinstance(row, dict)
        ]
        if benchmark_bits:
            lines.append(" · ".join(benchmark_bits) + ".")
        chokepoints = structure.get("chokepoints") or {}
        hormuz = next(
            (
                row for row in (chokepoints.get("rows") or [])
                if isinstance(row, dict) and row.get("name") == "Strait of Hormuz"
            ),
            None,
        )
        if hormuz and hormuz.get("q1_2026_mbd") is not None:
            lines.append(
                f"Strait of Hormuz {num(hormuz.get('q1_2026_mbd'), 1, suffix='mbd')} "
                f"(EIA {esc(chokepoints.get('latest_period', 'dated'))} reference; not live)."
            )
        india_structure = structure.get("india") or {}
        if india_structure.get("crude_import_dependence_pct") is not None:
            lines.append(
                "India crude import dependence "
                f"{num(india_structure.get('crude_import_dependence_pct'), 1, suffix='%')}."
            )
    elif structure:
        lines.append(
            "\n🏗 Oil market structure unavailable: "
            f"{esc(structure.get('reason', 'not present in this snapshot'))}."
        )

    lines.append(
        "\n<i>Context only: the correlation is associational; Ballast is a gross "
        "spot-proxy scale, not an observed margin call; Cushing capacity and "
        "chokepoint flows are dated references, not live constraints; cargo, "
        "margin and India outputs are editable scenarios. Nothing here enters "
        "the Seiche stress composite.</i>"
    )
    return "\n".join(lines) + FOOT


def fmt_estuary(payload: dict | None) -> str:
    """The Estuary headline plus the Passage's untouched-holdout verdict."""
    if not payload:
        return "The Estuary did not answer, absence is not calm."
    if payload.get("ok") is False:
        return ("The Estuary has no current reading: "
                f"{esc(payload.get('reason', 'unknown reason'))}.")

    head = payload.get("headline") or {}
    lines = [f"🌐 <b>The Estuary · FX × materials</b>: "
             f"as of {esc(payload.get('as_of', '?'))}", "",
             f"Regime: <b>{esc(head.get('regime', '?'))}</b>",
             f"Upstream pressure <b>{num(head.get('upstream_pressure'), 1)}</b>/100 "
             f"vs funding priced <b>{num(head.get('funding_priced'), 1)}</b>/100 "
             f"→ Passage gap <b>{num(head.get('transmission_gap'), 1, signed=True)}</b>",
             f"FX {num(head.get('fx_pressure'), 1)} · materials "
             f"{num(head.get('materials_pressure'), 1)} · coverage "
             f"{num(head.get('coverage_pct'), 1, suffix='%')}"]
    if head.get("verdict"):
        lines.append(f"\n{esc(head['verdict'])}")

    leaders = payload.get("leaders") or {}
    fx = next(iter(leaders.get("fx") or []), {})
    material = next(iter(leaders.get("materials") or []), {})
    if fx or material:
        bits = []
        if fx:
            bits.append(f"FX: {esc(fx.get('label') or fx.get('key') or '?')} "
                        f"({num(fx.get('pressure'), 0)})")
        if material:
            bits.append(f"physical: {esc(material.get('label') or material.get('key') or '?')} "
                        f"({num(material.get('pressure'), 0)})")
        lines.append("Loudest upstream rows · " + " · ".join(bits))

    passage = payload.get("passage") or {}
    lines.append(
        "\n<b>The Passage holdout ledger</b>: "
        f"{passage.get('earned', 0)} earned · "
        f"{passage.get('tentative', 0)} tentative · "
        f"{passage.get('not_earned', 0)} not earned"
    )
    earned = next((edge for edge in (passage.get("edges") or [])
                   if edge.get("status") == "earned"), None)
    if earned:
        lines.append(
            f"Earned: {esc(earned.get('source'))} → {esc(earned.get('target'))} "
            f"at {earned.get('lag_bd', '?')}bd · holdout r "
            f"{num(earned.get('corr_holdout'), 2, signed=True)}."
        )
    lines.append(
        "\n<i>Context only: targets and lags are selected on the first 60% "
        "of history and must survive the untouched final 40%. Earned does not "
        "mean causal; the gap never enters the Seiche composite.</i>"
    )
    return "\n".join(lines) + FOOT


CHINA_TOPIC_URL = f"{SITE}/markets/china-macro/"
_CHINA_SERIES_LABELS = {
    "CN.NBS.CPI_INDEX": ("Consumer Price Index (The same month last year=100)"),
    "CN.NBS.INDUSTRIAL_VALUE_ADDED_YOY": (
        "Value-added of Industrial Enterprises above Designated Size, "
        "Growth Rate (The same period last year=100)(%)"
    ),
    "CN.NBS.MANUFACTURING_PMI": "Manufacturing Purchasing Managers' Index (%)",
    "CN.NBS.PPI_INDEX": (
        "Producer Price Index for Industrial Products (The same month last year=100)"
    ),
}
_CHINA_SERIES_IDS = tuple(_CHINA_SERIES_LABELS)
_CHINA_SERIES_KEYS = frozenset(
    {
        "series_id",
        "catalogid",
        "catalog_label",
        "row_id",
        "i",
        "ek",
        "ek_dp",
        "dp",
        "dp_name",
        "label",
        "reference_release_url",
        "release_url",
        "source_unit_label_exact",
        "source_unit_semantically_authoritative",
        "semantic_contract",
        "value_publication",
    }
)
_CHINA_SEMANTIC_KEYS = frozenset(
    {
        "value_kind",
        "canonical_unit",
        "comparison_base",
        "transform",
        "threshold",
    }
)
_CHINA_COMMON_KEYS = frozenset(
    {
        "status",
        "evidence_status",
        "as_of",
        "schema",
        "available",
        "dataset",
        "publisher",
        "source_url",
        "context_only",
        "scoring_eligible",
        "cn_cny_gauge_eligible",
        "values_published",
        "raw_evidence_included",
        "history_included",
        "public_distribution",
        "rights_status",
        "terms_url",
        "series_catalog",
        "series_count",
        "reading",
        "boundaries",
    }
)
_CHINA_AVAILABLE_KEYS = _CHINA_COMMON_KEYS | frozenset(
    {
        "source_registry_ids",
        "revision_id",
        "predecessor_revision_id",
        "knowledge_time",
        "provenance",
        "attestation",
    }
)
_CHINA_STRUCTURAL_KEYS = _CHINA_COMMON_KEYS | frozenset({"reason_code"})
_CHINA_PROVENANCE_KEYS = frozenset({"manifest_sha256", "owner_attestation"})
_CHINA_ATTESTATION_KEYS = frozenset(
    {
        "schema",
        "algorithm",
        "domain",
        "export_id",
        "signer_key_id",
        "signed_at",
        "manifest_sha256",
        "public_projection_sha256",
        "signature",
    }
)
_CHINA_CLOCK_KEYS = frozenset(
    {
        "snapshot_generated_at",
        "evaluation_at",
        "latest_domain_as_of",
        "domains",
        "excluded_from_observation_clocks",
        "boundary",
        "selected_evidence_as_of",
    }
)
_CHINA_CLOCK_DOMAINS = frozenset(
    {
        "money_markets",
        "forex",
        "capital_markets",
    }
)
_CHINA_CLOCK_BOUNDARY = (
    "Response time never advances a source or observation as-of clock."
)
_CHINA_EXPORT_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_CHINA_MAX_FUTURE_SKEW = timedelta(minutes=5)


def _lower_hex(value: object, length: int) -> bool:
    return (
        isinstance(value, str)
        and len(value) == length
        and all(character in "0123456789abcdef" for character in value)
    )


def _canonical_utc_instant(value: object) -> datetime | None:
    """Parse only the canonical UTC form emitted by the signed intake."""
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00").astimezone(timezone.utc)
    except (OverflowError, ValueError):
        return None
    timespec = "microseconds" if parsed.microsecond else "seconds"
    canonical = parsed.isoformat(timespec=timespec).replace("+00:00", "Z")
    return parsed if canonical == value else None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _china_projection(payload: object) -> dict | None:
    """Return the narrow metadata view only when every safety boundary holds.

    The backend performs the cryptographic and rights-policy validation. This
    second, deliberately closed check keeps the chat renderer from becoming a
    path by which a future or malformed payload can leak values, histories, or
    observation clocks.
    """
    if not isinstance(payload, dict):
        return None
    citation = payload.get("citation")
    clocks = payload.get("clocks")
    china = payload.get("china_macro")
    clock_domains = clocks.get("domains") if isinstance(clocks, dict) else None
    if (
        payload.get("ok") is not True
        or payload.get("schema") != "seiche.world-markets.v1"
        or payload.get("selection") != "china_macro"
        or payload.get("context_only") is not True
        or payload.get("as_of") is not None
        or payload.get("generated_at") is not None
        or not isinstance(citation, dict)
        or citation.get("topic_url") != CHINA_TOPIC_URL
        or citation.get("evidence_as_of") is not None
        or citation.get("generated_at") is not None
        or not isinstance(clocks, dict)
        or set(clocks) != _CHINA_CLOCK_KEYS
        or clocks.get("selected_evidence_as_of") is not None
        or clocks.get("snapshot_generated_at") is not None
        or clocks.get("evaluation_at") is not None
        or clocks.get("latest_domain_as_of") is not None
        or not isinstance(clock_domains, dict)
        or set(clock_domains) != _CHINA_CLOCK_DOMAINS
        or any(value is not None for value in clock_domains.values())
        or clocks.get("excluded_from_observation_clocks")
        != ["china_macro.knowledge_time"]
        or clocks.get("boundary") != _CHINA_CLOCK_BOUNDARY
        or not isinstance(china, dict)
    ):
        return None

    available = china.get("available")
    if not isinstance(available, bool):
        return None
    expected_keys = _CHINA_AVAILABLE_KEYS if available else _CHINA_STRUCTURAL_KEYS
    if set(china) != expected_keys:
        return None
    expected_status = "restricted" if available else "structural"
    expected_evidence = "restricted" if available else "unavailable"
    required_false = (
        "scoring_eligible",
        "cn_cny_gauge_eligible",
        "values_published",
        "raw_evidence_included",
        "history_included",
    )
    if (
        payload.get("status") != expected_status
        or china.get("status") != expected_status
        or china.get("evidence_status") != expected_evidence
        or china.get("schema") != "seiche.nbs-macro-context.v1"
        or china.get("dataset") != "CN.NBS.MACRO_CONTEXT"
        or china.get("publisher") != "National Bureau of Statistics of China"
        or china.get("source_url")
        != "https://data.stats.gov.cn/dg/website/page.html#/pc/national/en/monthData"
        or china.get("terms_url")
        != "https://www.stats.gov.cn/english/nbs/200701/t20070104_59236.html"
        or china.get("context_only") is not True
        or china.get("as_of") is not None
        or any(china.get(field) is not False for field in required_false)
        or china.get("public_distribution") != "metadata_only"
        or china.get("rights_status") != "redistribution_review_required"
        or isinstance(china.get("series_count"), bool)
        or china.get("series_count") != 4
    ):
        return None

    rows = china.get("series_catalog")
    if not isinstance(rows, list) or len(rows) != 4:
        return None
    safe_rows = []
    for expected_id, row in zip(_CHINA_SERIES_IDS, rows):
        expected_label = _CHINA_SERIES_LABELS[expected_id]
        if not isinstance(row, dict) or set(row) != _CHINA_SERIES_KEYS:
            return None
        semantic = row.get("semantic_contract")
        if (
            row.get("series_id") != expected_id
            or row.get("label") != expected_label
            or row.get("value_publication") != "withheld_pending_rights_review"
            or not isinstance(semantic, dict)
            or set(semantic) != _CHINA_SEMANTIC_KEYS
            or any(
                value is not None and not isinstance(value, str)
                for value in semantic.values()
            )
        ):
            return None
        safe_rows.append({"series_id": expected_id, "label": expected_label})

    knowledge_time = china.get("knowledge_time")
    if available:
        provenance = china.get("provenance")
        attestation = china.get("attestation")
        revision_id = china.get("revision_id")
        predecessor_revision_id = china.get("predecessor_revision_id")
        if (
            not isinstance(revision_id, str)
            or _CHINA_EXPORT_ID_RE.fullmatch(revision_id) is None
            or (
                predecessor_revision_id is not None
                and (
                    not isinstance(predecessor_revision_id, str)
                    or _CHINA_EXPORT_ID_RE.fullmatch(predecessor_revision_id) is None
                )
            )
            or china.get("source_registry_ids")
            != ["nbs_monthly_data_browser", "nbs_terms_of_service"]
            or not isinstance(provenance, dict)
            or set(provenance) != _CHINA_PROVENANCE_KEYS
            or provenance.get("owner_attestation") != "ed25519"
            or not _lower_hex(provenance.get("manifest_sha256"), 64)
            or not isinstance(attestation, dict)
            or set(attestation) != _CHINA_ATTESTATION_KEYS
            or attestation.get("schema") != "seiche.nbs-owner-export-signature.v1"
            or attestation.get("algorithm") != "ed25519"
            or attestation.get("domain") != "seiche-nbs-owner-export-v1"
            or not isinstance(attestation.get("export_id"), str)
            or _CHINA_EXPORT_ID_RE.fullmatch(attestation["export_id"]) is None
            or attestation.get("export_id") != revision_id
            or attestation.get("manifest_sha256") != provenance.get("manifest_sha256")
            or not _lower_hex(attestation.get("signer_key_id"), 64)
            or not _lower_hex(attestation.get("public_projection_sha256"), 64)
            or not _lower_hex(attestation.get("signature"), 128)
        ):
            return None
        evidence_time = _canonical_utc_instant(knowledge_time)
        signature_time = _canonical_utc_instant(attestation.get("signed_at"))
        latest_allowed = _utc_now() + _CHINA_MAX_FUTURE_SKEW
        if (
            evidence_time is None
            or signature_time is None
            or signature_time < evidence_time
            or evidence_time > latest_allowed
            or signature_time > latest_allowed
        ):
            return None
    elif knowledge_time is not None:
        return None
    return {
        "available": available,
        "status": expected_status,
        "knowledge_time": knowledge_time,
        "series": safe_rows,
    }


def fmt_china_macro(payload: dict | None) -> str:
    """Render only the safe identity projection, never observations."""
    view = _china_projection(payload)
    if view is None:
        return (
            "🇨🇳 <b>China macro context unavailable</b>\n\n"
            "The served metadata contract did not pass the bot's boundary "
            "checks. No series identities or values are displayed.\n\n"
            f"Evidence page: {CHINA_TOPIC_URL}"
        )

    lines = [
        "🇨🇳 <b>China macro evidence catalog</b>",
        "",
        f"Status: <b>{esc(view['status'])}</b> · 4 identities · 0 values",
    ]
    if view["available"]:
        lines.extend(
            [
                "A trusted owner-attested Seiche export is present; values remain "
                "withheld pending redistribution review.",
                f"Knowledge time: <code>{esc(view['knowledge_time'])}</code> "
                "(evidence receipt, not an observation date).",
            ]
        )
    else:
        lines.append(
            "The reviewed structural catalog is present; no trusted owner "
            "export is currently available."
        )
    lines.append("")
    for row in view["series"]:
        lines.append(f"• {esc(row['label'])} · <code>{esc(row['series_id'])}</code>")
    lines.extend(
        [
            "",
            "<i>Metadata only. No NBS value, raw export, or history is shown. "
            "Owner attestation is not an NBS digital signature. This context "
            "cannot enter Seiche scoring or the CN-CNY gauge.</i>",
            f"Evidence page: {CHINA_TOPIC_URL}",
        ]
    )
    return "\n".join(lines)


def fmt_analogs(wrecks: dict | None) -> str:
    eps = (wrecks or {}).get("episodes") or []
    if not eps:
        return "The wreck ledger did not answer, try again shortly."
    lines = ["🕰 <b>The wreck ledger</b>: what the board read before past storms", ""]
    for e in eps[:6]:
        then = next((b for b in (e.get("board") or []) if b.get("offset_bd") == 0),
                    None) or next(iter(e.get("board") or []), {})
        lines.append(f"• <b>{esc(e.get('date'))}</b>: {esc(e.get('episode'))}\n"
                     f"  board then: {esc(then.get('regime', '?'))} "
                     f"{then.get('value', '?')}/100")
    lines.append(f"\nReplay any date yourself: {SITE} (Time Machine).")
    return "\n".join(lines) + FOOT


def _proof_evidence(pub: dict | None) -> dict:
    proof = (pub or {}).get("proof") or {}
    evidence = proof.get("historical_evidence") or (
        (pub or {}).get("historical_evidence")
    )
    if isinstance(evidence, dict):
        return evidence
    return {
        "status": "FINAL_VINTAGE_CONSTRUCTION_PIT",
        "validated_backtest_eligible": False,
        "real_money_eligible": False,
        "reason": "the public API did not serve a verified as-published data cut",
    }


def _eligibility(value) -> str:
    return "YES" if value is True else "NO"


def fmt_proof(pub: dict | None) -> str:
    proof = (pub or {}).get("proof") or {}
    if not proof.get("n_events"):
        return "The proof scoreboard did not answer, try again shortly."
    evidence = _proof_evidence(pub)
    ci = proof.get("recall_ci95") or [None, None]
    ml = proof.get("median_lead_d")
    lines = ["📜 <b>The PROOF historical diagnostic</b>: misses included", "",
             f"Status: <code>{esc(evidence.get('status'))}</code>",
             "Validated-backtest eligible: "
             f"<b>{_eligibility(evidence.get('validated_backtest_eligible'))}</b> · "
             "real-money eligible: "
             f"<b>{_eligibility(evidence.get('real_money_eligible'))}</b>", "",
             f"Recall: <b>{pct(proof.get('recall'))}</b> "
             f"(95% CI {pct(ci[0])}-{pct(ci[1])}) over {proof.get('n_events')} events",
             f"Precision (runs): {pct(proof.get('precision_runs'))} · "
             f"base rate {pct(proof.get('base_rate'), 1)}",
             (f"Median lead: {ml:.0f} days" if isinstance(ml, (int, float))
              else "Median lead: n/a (no hit leads on record)")]
    if evidence.get("reason"):
        lines.append(f"\n<i>Boundary: {esc(evidence.get('reason'))}</i>")
    lines.append("\nEvery episode with its verdict (hits AND misses) is on "
                 f"the board: {SITE}/#proof. The served status and flags are "
                 "authoritative for what this record can support.")
    return "\n".join(lines) + FOOT


def fmt_letter(index: list | None) -> str:
    if not index:
        return "The dispatch index did not answer, the letters live at seiche.info."
    d = index[0]
    lines = [f"✉️ <b>{esc(d.get('title'))}</b>",
             f"{esc(d.get('date'))} · tag {esc(d.get('tag'))}", "",
             esc(d.get("summary", "")),
             f"\nRead it: {SITE}/dispatches/{urllib.parse.quote(d.get('slug', ''))}.md"]
    return "\n".join(lines) + FOOT


def latest_article(feed: dict | None) -> dict | None:
    """Validate the shared JSON Feed receipt before Telegram quotes it."""
    if not isinstance(feed, dict) or feed.get("version") != "https://jsonfeed.org/version/1.1":
        return None
    items = feed.get("items")
    item = items[0] if isinstance(items, list) and items else None
    receipt = (item or {}).get("_liquidity_lab") or {}
    if (
        not isinstance(item, dict)
        or not item.get("title")
        or not item.get("summary")
        or not item.get("url")
        or not item.get("content_text")
        or (receipt.get("quality_gate") or {}).get("status") != "PASS"
        or (receipt.get("authority") or {}).get("factual_authority")
        != "published_article_only"
        or (receipt.get("authority") or {}).get("training_allowed") is not False
    ):
        return None
    return item


def fmt_article(feed: dict | None) -> str:
    article = latest_article(feed)
    if article is None:
        return ("Today's article feed did not answer or failed its publication "
                f"receipt. Nothing is reconstructed in Telegram; use {SITE}/articles/.")
    receipt = article.get("_liquidity_lab") or {}
    kind = str(receipt.get("article_type") or "analysis").replace("_", " ")
    return "\n".join([
        f"📰 <b>{esc(article['title'])}</b>",
        f"{esc(str(article.get('date_published') or '')[:10])} · {esc(kind)}", "",
        esc(article["summary"]),
        f"\nRead the full article: {esc(article['url'])}",
    ]) + FOOT


def _ask_sibling_chips(res: dict) -> list[str]:
    """Labeled sibling reads already on the payload. Never a fused score."""
    pack = res.get("context_pack") if isinstance(res.get("context_pack"), dict) else res
    if not isinstance(pack, dict):
        return []
    chips = []
    seiche = pack.get("seiche") if isinstance(pack.get("seiche"), dict) else None
    if seiche:
        composite = seiche.get("composite") if isinstance(seiche.get("composite"), dict) else seiche
        regime = (composite or {}).get("regime") or seiche.get("regime")
        if seiche.get("available") is False:
            chips.append("Seiche: UNAVAILABLE")
        elif regime:
            chips.append(f"Seiche: {esc(regime)}")
    liquilens = pack.get("liquilens") if isinstance(pack.get("liquilens"), dict) else None
    if liquilens:
        if (liquilens.get("available") is False
                or str(liquilens.get("reading") or "").upper() == "UNAVAILABLE"):
            chips.append("LiquiLens: UNAVAILABLE")
        else:
            chips.append("LiquiLens: attached")
    undertow = pack.get("undertow") if isinstance(pack.get("undertow"), dict) else None
    if undertow:
        if undertow.get("available") is False:
            chips.append("Undertow: UNAVAILABLE")
        else:
            chips.append("Undertow: attached")
    siblings = pack.get("siblings")
    if isinstance(siblings, list):
        for row in siblings[:4]:
            if not isinstance(row, dict) or not row.get("label"):
                continue
            state = row.get("state") or row.get("reading") or row.get("status") or "attached"
            chips.append(f"{esc(row['label'])}: {esc(state)}")
    return chips


def fmt_ask(res) -> str:
    if res is ASK_BUSY:
        return ("The desk assistant is at its shared answer limit right now, "
                "so this question was dropped, not queued: nothing is holding "
                "it and no reply is coming. This is a pace limit, not an "
                "outage, and the board itself is live. Send the question "
                "again in a minute, or use /now for the current gauge."
                + FOOT)
    if not res:
        return "The desk assistant did not answer. Try again shortly."
    if isinstance(res, dict):
        ans = res.get("answer") or res.get("text") or res.get("detail") or ""
        lines = [esc(ans).strip()]
        cites = res.get("citations") or res.get("sources") or []
        if cites:
            lines.append("\n<i>Sources: " + esc(" · ".join(str(c) for c in cites)) + "</i>")
        chips = _ask_sibling_chips(res)
        if chips:
            lines.append("")
            lines.append(" · ".join(chips))
            lines.append("<i>Labeled sibling reads. Not a joint score.</i>")
        return "\n".join(lines) or "The desk assistant returned an empty answer."
    return esc(str(res))


# ------------------------------------------------ cross-desk (LiquiLens) ----
TIER_ICON = {"red": "🔴", "orange": "🟠", "yellow": "🟡", "green": "🟢"}
PLUMB_LEVEL = {"CALM": 0, "EROSION": 1, "STRAIN": 2}
INST_LEVEL = {"green": 0, "yellow": 1, "orange": 2, "red": 3}


def _plumb_level(regime) -> int | None:
    if not regime:
        return None
    return PLUMB_LEVEL.get(str(regime).upper(), 3)


def fmt_institutions(board: dict | None) -> str:
    if not board or not board.get("rows"):
        return ("LiquiLens's desk did not answer, the institutions board is at "
                "https://liquilens.in/. Absence is not calm.")
    rows = board["rows"]
    t = board.get("tiers", {})
    tier_line = " · ".join(f"{TIER_ICON[k]} {v}" for k, v in t.items() if v)
    lines = [f"🏦 <b>The institutions desk</b> (LiquiLens, read verbatim): "
             f"{esc(board.get('as_of'))}",
             f"{len(rows)} institutions scored · {tier_line}", ""]
    for r in rows[:5]:
        # the other desk's schema is not ours to trust: degrade, never vanish
        pd12 = (r.get("hazard") or {}).get("pd_12m")
        pd_s = f"{pd12 * 100:.2f}%" if isinstance(pd12, (int, float)) else "n/a"
        lines.append(f"{TIER_ICON.get(r.get('tier'), '·')} "
                     f"{esc(r.get('name') or r.get('slug') or '?')}: "
                     f"12m failure PD {pd_s}")
    lines.append("\n<i>Institutions are LiquiLens's desk: liquilens.in · "
                 "@LiquiLens_bot. Plumbing is this desk's.</i>")
    return "\n".join(lines)


def _worst_tier(board) -> str | None:
    """LiquiLens worst published tier. Unknown tiers rank as worst."""
    rows = (board or {}).get("rows") or []
    if not rows:
        return None
    row = max(rows, key=lambda r: INST_LEVEL.get(r.get("tier"), 3))
    return str(row.get("tier") or "unknown")


def _tandem_reads(gauge: dict | None, board: dict | None) -> dict | None:
    """Independent labeled snapshots. None if either public API is missing."""
    regime = (gauge or {}).get("regime")
    tier = _worst_tier(board)
    if not regime or not tier:
        return None
    return {"seiche": str(regime).upper(), "liquilens": str(tier).lower()}


def fmt_tandem(gauge: dict | None, board: dict | None) -> str:
    """Two labeled public-API reads. Not a fused alarm."""
    p = _plumb_level((gauge or {}).get("regime"))
    tier = _worst_tier(board)
    lines = ["🔀 <b>Labeled reads: Seiche and LiquiLens</b>", ""]
    if p is None and tier is None:
        return "\n".join(lines + ["Neither desk answered. Absence is not calm: "
                                  "check seiche.info and https://liquilens.in/ directly."])
    if p is not None:
        lines.append(f"Seiche (funding): <b>{esc(gauge.get('regime'))}</b> "
                     f"{gauge.get('index')}/100 · Tell {gauge.get('tell')}")
    else:
        lines.append("Seiche (funding): did not answer, absence is not calm.")
    if tier is not None:
        n_watch = sum(1 for r in board["rows"] if r.get("tier") != "green")
        lines.append(f"LiquiLens (institutions): worst tier "
                     f"{TIER_ICON.get(tier, '')} <b>{tier.upper()}</b> · "
                     f"{n_watch} of {len(board['rows'])} on watch")
    else:
        lines.append("LiquiLens (institutions): board did not answer.")
    lines.append("")
    reads = _tandem_reads(gauge, board)
    if reads is not None:
        lines.append(_labeled_tandem_line(reads))
    lines.append("\n<i>Two desks, two public APIs. Not a joint score.</i>")
    return "\n".join(lines)


def _labeled_tandem_line(reads: dict) -> str:
    """Name each desk's read. Do not invent a blended alarm."""
    return (f"Seiche reads {esc(reads['seiche'])}. "
            f"LiquiLens worst tier is {esc(reads['liquilens'])}. "
            "Labeled reads only. Not a joint score.")


WHERE_CARD = (
    "<b>Where the lab publishes</b>\n\n"
    "One daily card:\n"
    "https://t.me/LiquidityLabDesk\n\n"
    "Dollar funding: @seiche_desk_bot\n"
    "Institutions: @LiquiLens_bot\n"
    "Exit cost: @undertow_LiquiLens_bot\n\n"
    "Crypto is a separate brand, not the Lab card:\n"
    "@LiquidityCryptoDesk · @liquilens_crypto_bot\n\n"
    "Named-list software: https://liquilens.in/access/\n\n"
    "Three desks, one daily card. Screens, not a joint score."
)


ATLAS_CARD = (
    "🗺 <b>Global Money Market Atlas</b>\n\n"
    "A public map of money, foreign-exchange, and capital-market plumbing. "
    "Open the crawlable market pages for place and instrument context, or "
    "use the bounded JSON API for agent workflows.\n\n"
    "The Atlas preserves source, clock, coverage, and rights boundaries. A "
    "missing or restricted row stays unavailable; Telegram never reconstructs "
    "or substitutes it. Research context only, not investment advice."
)


HELP = (
    "/research [topic]: connected source, funding and market research\n"
    "🌊 <b>Seiche</b>: public US dollar-funding desk, from free public data.\n\n"
    "/now: the gauge: regime, composite, the Tell\n"
    "/snap: the forwardable card\n"
    "/ask &lt;question&gt;: desk assistant, grounded in the live board\n"
    "/letter: today's dispatch\n"
    "/tandem: labeled Seiche and LiquiLens reads (not a joint score)\n"
    "/atlas: Global Money Market Atlas pages and bounded API\n"
    "/china: China macro evidence identities (metadata only; no values)\n"
    "/where: the three public desks\n"
    "/privacy: what this bot stores and where questions travel\n"
    "/delete_me: delete this private chat's bot-owned records\n"
    "/help: this list\n"
    "/start: follow the 11:30 UTC letter + state-change alerts\n"
    "/stop: unsubscribe in DM\n\n"
    "In a private chat, just type a question, no slash needed. Type "
    "@seiche_desk_bot in any other chat to drop the live gauge card there.\n\n"
    "Free public good: no paywall, no sign-in. Institutions are "
    "@LiquiLens_bot's desk."
)


PRIVACY = (
    "🔐 <b>Privacy and deletion</b>\n\n"
    "For delivery, this bot stores your Telegram chat ID and follow time. "
    "It also keeps a one-minute /ask rate-limit window, first-touch and "
    "activation attribution under a keyed pseudonymous actor, and referral "
    "or growth-event rows. Ordinary message text is not written to these "
    "bot state files.\n\n"
    "/ask sends up to 600 characters of your question to api.seiche.info in "
    "the request URL, so it may appear in that service's operational HTTP "
    "logs. /delete_me removes every bot-state record attributable to this "
    "private chat; it cannot remove API-server logs or copies Telegram keeps "
    "under its own terms. /stop only ends future deliveries."
)


# ----------------------------------------------------------------- letter ---
def fmt_daily_letter() -> str:
    today = date.today().strftime("%d %b %Y")
    gauge = api_get("/api/gauge")
    gauge_history_append(gauge)   # the letter is the sparkline's daily heartbeat
    pub = api_get("/api/public")
    overview = api_get("/api/overview")
    lines = [f"🌊 <b>Seiche morning letter</b>: {today}", ""]
    if not gauge:
        lines.append("The board did not answer this morning. No number is shown "
                     f"rather than a stale one; the gauge is at {SITE}.")
        return "\n".join(lines)
    line = ((pub or {}).get("conclusion") or {}).get("line")
    lines.append(f"{_regime_icon(gauge.get('regime'))} "
                 + (esc(line) if line else
                    f"Regime <b>{esc(gauge.get('regime'))}</b>, composite "
                    f"{gauge.get('index')}/100."))
    nt = gauge.get("next_turn") or {}
    if nt.get("date"):
        lines.append(f"Next turn {esc(nt['date'])} "
                     f"({esc(nt.get('mode', '').replace('_', ' '))}): forecast "
                     f"{nt.get('forecast_bp')}bp, severity {nt.get('severity')}/5.")
    for w in (gauge.get("crunch_windows") or [])[:2]:
        lines.append(f"⚠ {esc(w.get('date'))}: {esc(w.get('reason'))}")
    nav = (overview or {}).get("navigator") or {}
    if nav.get("ok"):
        lines.append(f"Navigator: P(event, 5bd) {pct(nav.get('p_event_5bd'))}.")
    flags = (((overview or {}).get("engines") or {}).get("scuttlebutt")
             or {}).get("flags") or []
    if flags:
        lines.append(f"🗞 {esc(flags[0])} (press attention; display only, "
                     "feeds no score).")

    # Sibling desks, labeled and fail-closed.
    board = ll_get("/failure-radar/board")
    t = _worst_tier(board)
    if t is not None:
        n_watch = sum(1 for r in board["rows"] if r.get("tier") != "green")
        lines.append(f"\n🏦 <b>LiquiLens:</b> {len(board['rows'])} scored · "
                     f"worst {TIER_ICON.get(t, '')} {t.upper()} · "
                     f"{n_watch} on watch")
    else:
        lines.append("\n🏦 LiquiLens: board did not answer.")
    lines.append(_undertow_lane(ut_get("/board.json")))
    lines.append("Labeled sibling reads. Not a joint score.")

    article = latest_article(board_get(ARTICLE_FEED_URL))
    if article:
        receipt = article.get("_liquidity_lab") or {}
        kind = str(receipt.get("article_type") or "analysis").replace("_", " ")
        lines.append(f"\n📰 <b>Today's editorial ({esc(kind)}):</b> "
                     f"{esc(article.get('title'))}\n{esc(article.get('summary'))}\n"
                     f"{esc(article.get('url'))}")
    else:
        lines.append(f"\n📰 Today's editorial did not clear its public feed "
                     f"receipt; nothing was reconstructed here. {SITE}/articles/")

    idx = board_get(f"{SITE}/dispatches/index.json")
    if isinstance(idx, list) and idx:
        d = idx[0]
        lines.append(f"\n✉️ Fixed-order dispatch: <b>{esc(d.get('title'))}</b>\n"
                     f"{SITE}/dispatches/{urllib.parse.quote(d.get('slug', ''))}.md")
    return "\n".join(lines) + FOOT


def _seiche_lane(gauge: dict | None) -> str:
    if not gauge:
        return "🌊 Seiche: unavailable, not calm"
    idx = gauge.get("index")
    idx_s = "?" if idx is None else idx
    tell = gauge.get("tell")
    tell_s = f" · Tell {tell:+.0f}" if isinstance(tell, (int, float)) else ""
    return (f"🌊 Seiche: {esc(gauge.get('regime') or '?')} "
            f"{idx_s}{tell_s}")


def _liquilens_lane(board: dict | None) -> str:
    if not board or not board.get("rows"):
        return "🏦 LiquiLens: board did not answer"
    watch = [esc(row.get("name") or row.get("slug") or "unnamed")
             for row in board["rows"]
             if row.get("tier") in ("red", "orange", "yellow")][:3]
    n = len(board["rows"])
    if watch:
        return f"🏦 LiquiLens: {n} scored · on watch: {', '.join(watch)}"
    return f"🏦 LiquiLens: {n} scored · on watch: none"


def _undertow_exit_band(board: dict) -> str | None:
    """Free $100M large-cap exit band. Absence is dark, never invented."""
    info = board.get("informational")
    exit_cost = info.get("exit_cost") if isinstance(info, dict) else None
    buckets = exit_cost.get("buckets") if isinstance(exit_cost, dict) else None
    large = buckets.get("large") if isinstance(buckets, dict) else None
    if not isinstance(large, dict):
        return None
    costs = large.get("costs") if isinstance(large.get("costs"), dict) else {}
    if isinstance(costs.get("impact_bp"), (int, float)):
        return f"{costs['impact_bp']:g}bp"
    for row in costs.get("bands") or []:
        if not isinstance(row, dict):
            continue
        try:
            position = float(row.get("position_usd"))
        except (TypeError, ValueError):
            continue
        if position != 100_000_000:
            continue
        exact = row.get("impact_bp")
        if isinstance(exact, (int, float)):
            return f"{exact:g}bp"
        band = row.get("impact_band_bp")
        if isinstance(band, str) and band.strip():
            return band.strip()
    return None


def _undertow_segment_lane(board: dict) -> str | None:
    """The free board's segment tiers, worst news first.

    The free board now withholds its exit cost buckets (paid point estimates,
    and buckets whose price inputs lost their rights), so a missing exit band
    no longer means the board is dark. Every segment's tier stays free.
    PARTIAL means the board withholds the rating (fewer than two qualifying
    measures, or a failed validation replay), never calm.
    """
    segments = board.get("segments")
    if not isinstance(segments, dict):
        return None
    groups: dict[str, list[str]] = {}
    for name, row in segments.items():
        tier = row.get("tier") if isinstance(row, dict) else None
        if isinstance(tier, str) and tier.strip():
            groups.setdefault(tier.strip().upper(), []).append(esc(name))
    if not groups:
        return None
    order = sorted(groups, key=lambda tier: (tier == "PARTIAL", tier == "NORMAL"))
    parts = []
    for tier in order:
        names = ", ".join(groups[tier])
        if tier == "PARTIAL":
            parts.append(f"{names} PARTIAL (rating withheld, not calm)")
        else:
            parts.append(f"{names} {esc(tier)}")
    return "🌊 Undertow: " + "; ".join(parts)


def _undertow_lane(board: dict | None) -> str:
    if not isinstance(board, dict):
        return "🌊 Undertow: board dark"
    band = _undertow_exit_band(board)
    if not band:
        return _undertow_segment_lane(board) or "🌊 Undertow: board dark"
    segs = board.get("segments") if isinstance(board.get("segments"), dict) else {}
    equity = segs.get("EQUITY") if isinstance(segs.get("EQUITY"), dict) else {}
    tier = equity.get("tier")
    if not tier:
        info = board.get("informational") if isinstance(board.get("informational"), dict) else {}
        exit_cost = info.get("exit_cost") if isinstance(info.get("exit_cost"), dict) else {}
        tier = exit_cost.get("status")
    if tier:
        return f"🌊 Undertow: large-cap $100M exit {esc(band)} / {esc(tier)}"
    return f"🌊 Undertow: large-cap $100M exit {esc(band)}"


# The Lab card's News tab lead. Telegram's News tab previews a post's first
# lines to readers who do not follow the channel, so the card opens with one
# finding in plain words. Seiche's board is withheld and LiquiLens tiers are
# paused, so the lead reads only Undertow's free board: a scored market's
# tier, score and distance to the nearest tier line, and how many markets
# have their rating withheld. Tier lines from the board's own policy: a score
# is the mean stress percentile of a market's qualifying measures.
UNDERTOW_MARKET_NAMES = {
    "UST": "US Treasuries",
    "IG": "investment-grade credit",
    "HY": "high-yield credit",
    "EQUITY": "equities",
    "ETF": "ETFs",
    "FX": "currencies",
    "CN": "Chinese markets",
    "CRYPTO": "crypto",
    "BSTOCK": "tokenized stocks",
}
UNDERTOW_TIER_LINES = {"DEFICIENT": 0.90, "STRAINED": 0.75, "SURPLUS": 0.10}
UNDERTOW_SEVERITY = ("DEFICIENT", "STRAINED", "SURPLUS")
UNDERTOW_NEAR_LINE = 0.03


def _joined(items: list[str]) -> str:
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _ordinal(number: int) -> str:
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{'th' if 10 <= number % 100 <= 20 else suffix}"


def _undertow_market(key: str) -> str:
    return UNDERTOW_MARKET_NAMES.get(key, key)


def _undertow_line_tier(boundary: float, score: float) -> str | None:
    """The tier waiting across a tier line from this score."""
    probe = boundary + (0.001 if boundary > score else -0.001)
    if probe >= 0.90:
        return "DEFICIENT"
    if probe >= 0.75:
        return "STRAINED"
    if probe <= 0.10:
        return "SURPLUS"
    return "NORMAL"


def _lab_lead(board: dict | None) -> str | None:
    """One finding from Undertow's free board, or None to keep the card bare.

    Only a market with a published rating is read. A withheld market's
    candidate score and tier margin are audit-only, and a margin plus its line
    would give the candidate score back, so neither is ever read here.
    """
    segments = board.get("segments") if isinstance(board, dict) else None
    if not isinstance(segments, dict):
        return None
    scored: list[tuple[str, str, float, dict]] = []
    withheld = 0
    for key, row in segments.items():
        if not isinstance(row, dict):
            continue
        tier = str(row.get("tier") or "").strip().upper()
        score = row.get("score")
        coverage = row.get("coverage") if isinstance(row.get("coverage"), dict) else {}
        published = str(coverage.get("rating_status") or "PUBLISHED").upper() == "PUBLISHED"
        if (published and tier in (*UNDERTOW_SEVERITY, "NORMAL")
                and isinstance(score, (int, float)) and not isinstance(score, bool)):
            scored.append((str(key), tier, float(score), row))
        elif tier:
            withheld += 1
    if not scored:
        return None
    total = len(scored) + withheld
    gap = ""
    if withheld:
        verb = "has its rating" if withheld == 1 else "have their rating"
        gap = (f"; {withheld} of the {total} markets it tracks {verb} withheld, "
               "which is not calm")

    off = sorted((item for item in scored if item[1] in UNDERTOW_SEVERITY),
                 key=lambda item: (UNDERTOW_SEVERITY.index(item[1]), -item[2]))
    if off:
        key, tier, score, _row = off[0]
        return (
            f"<b>Undertow marks {esc(_undertow_market(key))} {tier}, at a score "
            f"of {score:.3f} on its liquidity stress scale.</b>\n"
            f"Why it matters: the score is where a market's qualifying liquidity "
            f"measures sit, on average, in their own stress history, so "
            f"{score:.3f} is the {_ordinal(round(score * 100))} percentile"
            f"{esc(gap)}."
        )

    near = []
    for key, tier, score, row in scored:
        margin = row.get("tier_margin") if isinstance(row.get("tier_margin"), dict) else {}
        boundary, distance = margin.get("nearest_boundary"), margin.get("margin")
        if not all(isinstance(value, (int, float)) and not isinstance(value, bool)
                   for value in (boundary, distance)):
            continue
        across = _undertow_line_tier(float(boundary), score)
        if 0 <= distance <= UNDERTOW_NEAR_LINE and across in UNDERTOW_SEVERITY:
            near.append((float(distance), key, score, float(boundary), across))
    if near:
        distance, key, score, boundary, across = min(near)
        side = "below" if score < boundary else "above"
        amount = f"{distance:.3f}" if distance >= 0.001 else "less than 0.001"
        return (
            f"<b>Undertow scores {esc(_undertow_market(key))} at {score:.3f}, "
            f"{amount} {side} the {boundary:g} line where it marks a market "
            f"{across}.</b>\n"
            f"Why it matters: the score is where a market's qualifying liquidity "
            f"measures sit, on average, in their own stress history, so "
            f"{score:.3f} is the {_ordinal(round(score * 100))} percentile"
            f"{esc(gap)}."
        )

    names = _joined([_undertow_market(key) for key, *_rest in scored])
    return (
        f"<b>Undertow rates {esc(names)} NORMAL today{esc(gap)}.</b>\n"
        "Why it matters: NORMAL means a market's qualifying liquidity measures "
        "sit, on average, between the 10th and 75th percentiles of their own "
        "stress history; a withheld rating means too few measures qualified or "
        "a validation replay failed, so it is a gap, not a reading."
    )


def fmt_channel_letter() -> str:
    """The only daily @LiquidityLabDesk card. Six-line, fail-closed lanes,
    led by one plain-words finding from Undertow's free board when it has one."""
    today = date.today().strftime("%d %b %Y")
    board = ut_get("/board.json")
    lead = _lab_lead(board)
    card = "\n".join([
        f"<b>Liquidity Lab</b> {today}",
        "",
        _seiche_lane(api_get("/api/gauge")),
        _liquilens_lane(ll_get("/failure-radar/board")),
        _undertow_lane(board),
        "Screens, not a joint score. Three doors below.",
    ])
    return f"{lead}\n\n{card}" if lead else card


# ------------------------------------------------------------------ wiring --


# ------------------------------------------------- share, fleet, keyboards

SHARE_TEXT = ("Free, open-source state estimation for US dollar funding "
              "stress, built from official public data: a live regime gauge, "
              "with the evidence organized and hypotheses tracked. No "
              "paywall, no sign in.")
SHARE_URL = ("https://t.me/share/url?url=" + BOT_URL + "?start=ref_shared"
             + "&text=" + urllib.parse.quote(SHARE_TEXT))

FLEET_ROW = [
    {"text": "\U0001f3e6 Institutions desk", "url": "https://t.me/LiquiLens_bot"},
    {"text": "\U0001f30a Markets desk", "url": "https://t.me/undertow_LiquiLens_bot"},
]
# The free channel is the fleet's top of funnel: a reader who joins it keeps
# receiving the lab long after this one conversation scrolls away.
LAB_ROW = [{"text": "\U0001f4e1 Liquidity Lab channel", "url": LAB_LINK}]


def _btn(text: str, data: str) -> dict:
    return {"text": text, "callback_data": data}


# Public evidence only: a small in-memory cache shields the shared API budget
# from repeated button taps. Source clocks remain in every returned card.
_RESEARCH_CACHE: dict = {}


def research_get(path: str):
    now = time.monotonic()
    cached = _RESEARCH_CACHE.get(path)
    if cached and now < cached[0]:
        return cached[1]
    payload = _get_json(f"{API}{path}", timeout=8, tries=1)
    payload = payload if isinstance(payload, dict) else None
    if len(_RESEARCH_CACHE) >= 32:
        _RESEARCH_CACHE.pop(next(iter(_RESEARCH_CACHE)))
    _RESEARCH_CACHE[path] = (time.monotonic() + (45 if payload else 5), payload)
    return payload


COMMUNITY_URL = "https://t.me/LiquidityLabTalk"
FUNDING_GROUPS = {
    "overview": ("Funding snapshot", ("policy.sofr", "policy.sofr_minus_iorb", "liquidity.reserves", "liquidity.tga", "liquidity.on_rrp")),
    "rates": ("Overnight funding", ("policy.sofr", "policy.effr", "policy.iorb", "policy.sofr_minus_iorb", "distribution.sofr.iqr")),
    "cash": ("Cash and facilities", ("liquidity.reserves", "liquidity.tga", "liquidity.on_rrp", "liquidity.srf", "liquidity.discount_window")),
    "credit": ("Commercial-paper funding", ("unsecured.cp_financial_3m", "unsecured.cp_nonfinancial_3m", "unsecured.treasury_3m", "unsecured.financial_cp_minus_treasury", "unsecured.nonfinancial_cp_minus_treasury")),
}


def _research_number(value) -> bool:
    import math
    return type(value) in (int, float) and math.isfinite(value)


def funding_keyboard() -> list:
    return [[_btn("Overnight rates", "/funding rates"), _btn("Cash buffers", "/funding cash")],
            [_btn("Credit funding", "/funding credit"), _btn("SOFR trend", "/trend SOFR")],
            [{"text": "Open funding charts", "url": SITE + "/"}],
            [_btn("All tools", "/menu"), _btn("Join the community", "/community")]]


def fmt_funding(payload: dict | None, topic: str = "overview") -> str:
    if topic not in FUNDING_GROUPS:
        return "Use /funding overview, /funding rates, /funding cash or /funding credit."
    if not isinstance(payload, dict) or payload.get("schema") != "seiche.money-market-desk.v1" or payload.get("ok") is not True:
        return "<b>Funding data unavailable</b>\nThe source did not return a current funding desk. Missing data are not calm. Try again or open the funding charts."
    title, ids = FUNDING_GROUPS[topic]
    metrics = {}
    sections = payload.get("sections")
    for section in sections if isinstance(sections, list) else []:
        if isinstance(section, dict):
            raw_metrics = section.get("metrics")
            for row in raw_metrics if isinstance(raw_metrics, list) else []:
                if isinstance(row, dict) and isinstance(row.get("id"), str):
                    metrics[row["id"]] = row
    lines = [f"<b>{title}</b>", f"Source as of {esc(payload.get('asof') or 'unavailable')}", ""]
    for metric_id in ids:
        row = metrics.get(metric_id, {})
        label = esc(str(row.get("label") or metric_id)[:100])
        freshness = str(row.get("freshness") or "unknown")
        available = row.get("status") == "available" and freshness in {"fresh", "aging"} and _research_number(row.get("value")) and bool(row.get("asof"))
        if not available:
            lines.extend([f"<b>{label}</b>: unavailable ({esc(freshness)})", ""])
            continue
        lines.append(f"<b>{label}</b>: {row['value']:g} {esc(row.get('unit', ''))}")
        delta_key = next((key for key in ("change_1d", "change_1w", "change_1m") if _research_number(row.get(key))), None)
        if delta_key:
            cadence = {"change_1d": "previous observation", "change_1w": "previous weekly observation", "change_1m": "previous monthly observation"}[delta_key]
            lines.append(f"Change vs {cadence}: {row[delta_key]:+g} {esc(row.get('change_unit', ''))}")
        lines.extend([f"{esc(row['asof'])} · {esc(freshness)}", "Source: " + esc(str(row.get("source") or "not supplied")[:120]), ""])
    lines.extend(["<i>Different publication cadences stay separate. Descriptive funding context; no trade signal.</i>",
                  "Compare the dated readings in the charts, then discuss what would change your interpretation."])
    return "\n".join(lines)


TREND_SERIES = {"SOFR", "EFFR", "IORB", "WRESBAL", "RRPONTSYD", "WALCL", "DGS3MO", "DGS2", "DGS10"}


def fmt_series_trend(payload: dict | None, mnemonic: str) -> str:
    if not isinstance(payload, dict):
        return "Series history is unavailable. /funding opens the latest source snapshot."
    provenance = payload.get("provenance") or {}
    if not isinstance(provenance, dict) or provenance.get("mnemonic") != mnemonic:
        return "The source did not identify the requested series. No trend is inferred."
    points = payload.get("points")
    if not isinstance(points, list):
        return "Series observations are unavailable. No trend is inferred."
    valid = [p for p in points if isinstance(p, list) and len(p) == 2 and isinstance(p[0], str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", p[0]) and _research_number(p[1])]
    if len(valid) != len(points) or len(valid) < 2 or any(a[0] >= b[0] for a, b in zip(valid, valid[1:])):
        return "Series history has missing or inconsistent observations. No continuous trend is inferred."
    first, last = valid[0], valid[-1]
    freshness = str(provenance.get("staleness") or "unknown")
    lines = [f"<b>{esc(mnemonic)} · {esc(provenance.get('label') or mnemonic)}</b>",
             f"{first[0]} → {last[0]} · {len(valid)} published observations",
             f"Evidence freshness: {esc(freshness)}", "",
             "<code>" + spark([p[1] for p in valid]) + "</code>",
             f"First: {first[1]:g} {esc(provenance.get('unit', ''))}",
             f"Last: {last[1]:g} {esc(provenance.get('unit', ''))}",
             f"Observed change: {last[1] - first[1]:+g} {esc(provenance.get('unit', ''))}", "",
             "Source: " + esc(str(provenance.get("source") or "unavailable")),
             "Retrieved: " + esc(str(provenance.get("fetched_at") or "not supplied")),
             "Historical observations; missing days are not filled. The sparkline shows direction, not a forecast."]
    if freshness != "fresh":
        lines.append("<b>This series is not confirmed fresh; do not read its last value as a current quote.</b>")
    return "\n".join(lines)


def fmt_tools_menu() -> str:
    return ("<b>Seiche research desk</b>\n\n"
            "Start with the question you want to answer:\n"
            "• <b>What changed in funding?</b> /funding shows source dates and changes.\n"
            "• <b>How did a series move?</b> /trend SOFR shows 20 published observations.\n"
            "• <b>What does it mean?</b> /ask answers from the served board.\n"
            "• <b>Where is the evidence?</b> /atlas and /research open the source network.\n\n"
            "/settings shows your delivery status. /community opens discussions and sharing. "
            "You can use these tools without following the daily letter.")


def community_keyboard() -> list:
    share = "https://t.me/share/url?" + urllib.parse.urlencode({
        "url": BOT_URL + "?start=tool_funding",
        "text": "Track dollar funding with dated source readings and history in Seiche. Join the Liquidity Lab discussion to compare the evidence."})
    return [[{"text": "Join Lab discussion", "url": COMMUNITY_URL}, {"text": "Follow public brief", "url": LAB_LINK}],
            [{"text": "Share funding tools", "url": share}],
            [{"text": "Review a bank", "url": "https://t.me/LiquiLens_bot?start=tool_review"},
             {"text": "Compare crypto exits", "url": "https://t.me/undertow_LiquiLens_bot?start=tool_workbench"}],
            [_btn("Back to tools", "/menu")]]


def fmt_community() -> str:
    return ("<b>Liquidity Lab · research together</b>\n\n"
            "Discuss Seiche funding readings, LiquiLens institution filings and Undertow market depth. "
            "The channel carries the public brief; the group is where readers can question the evidence.\n\n"
            "A useful contribution: what changed, the dated source, and what would change your conclusion. "
            "Keep personal account details private.\n\n"
            "Tap Join to enter the discussion, or Share to invite someone to try a useful tool.")


def keyboard_for(cmd: str) -> list | None:
    """Inline keyboard rows per command. A button tap IS a command."""
    if cmd in ("/start", "/menu"):
        return [[_btn("Funding snapshot", "/funding"), _btn("SOFR history", "/trend SOFR")],
                [_btn("Research tools", "/menu"), _btn("Community", "/community")],
                [{"text": "Read today's letter", "url": f"{SITE}/dispatches/"}]]
    if cmd in ("/funding", "/trend"):
        return funding_keyboard()
    if cmd == "/community":
        return community_keyboard()
    if cmd == "/settings":
        return [[_btn("Follow letter", "/start"), _btn("Stop deliveries", "/stop")],
                [_btn("Data and privacy", "/privacy"), _btn("Tools", "/menu")]]
    if cmd == "/help":
        return [[_btn("🌡 Full gauge", "/now"),
                 _btn("📰 Today's article", "/article")],
                [_btn("🗺 Market Atlas", "/atlas"),
                 _btn("🇨🇳 China evidence", "/china")],
                [
                 _btn("📨 Fixed-order letter", "/letter")], LAB_ROW]
    if cmd == "/now":
        return [[_btn("\U0001f4c9 Odds", "/odds"), _btn("\U0001f504 Turns", "/turns"),
                 _btn("\U0001f9fe Proof", "/proof")],
                [_btn("🛢 Oil × Funding", "/oil"),
                 _btn("🌐 FX × Materials", "/estuary")],
                [_btn("\U0001f5bc Card", "/snap"),
                 _btn("\U0001f4e8 Letter", "/letter"),
                 _btn("\U0001f4e4 Share", "/share")],
                FLEET_ROW]
    if cmd == "/snap":
        return [[{"text": "\U0001f4e4 Share Seiche", "url": SHARE_URL},
                 _btn("\U0001f321 Gauge now", "/now")], FLEET_ROW]
    if cmd in ("/odds", "/turns", "/analogs", "/proof", "/letter", "/article",
               "/institutions", "/tandem", "/ask"):
        return [[_btn("\U0001f321 Gauge now", "/now"),
                 _btn("\U0001f5bc Card", "/snap"),
                 _btn("\U0001f4e4 Share", "/share")], FLEET_ROW]
    if cmd in ("/oil", "/estuary"):
        other = ("\U0001f30d FX × Materials", "/estuary") \
            if cmd == "/oil" else ("\U0001f6e2 Oil × Funding", "/oil")
        return [[_btn(other[0], other[1]), _btn("\U0001f321 Gauge now", "/now")],
                [_btn("\U0001f4e4 Share", "/share")], FLEET_ROW]
    if cmd == "/china":
        return [[{"text": "🇨🇳 China evidence page", "url": CHINA_TOPIC_URL}],
                [_btn("\U0001f321 Gauge now", "/now"),
                 _btn("\U0001f4e4 Share", "/share")], FLEET_ROW]
    if cmd == "/atlas":
        return [
            [{"text": "🗺 Open Market Atlas", "url": MARKET_ATLAS_URL}],
            [{"text": "💱 Foreign exchange", "url": FOREX_ATLAS_URL},
             {"text": "🏛 Capital markets", "url": CAPITAL_MARKETS_ATLAS_URL}],
            [{"text": "{} Bounded JSON API", "url": MONEY_MARKETS_API_URL}],
            [_btn("🇨🇳 China evidence", "/china"),
             _btn("🌡 Gauge now", "/now")],
        ]
    if cmd == "/share":
        return [[{"text": "\U0001f4e4 Share Seiche", "url": SHARE_URL}],
                LAB_ROW, FLEET_ROW]
    if cmd == "/where":
        return [
            LAB_ROW,
            FLEET_ROW,
            [{"text": "Named-list software",
              "url": "https://liquilens.in/access/"}],
            [{"text": "Crypto channel", "url": CRYPTO_CHANNEL},
             {"text": "Crypto bot", "url": CRYPTO_BOT}],
        ]
    return None


def fmt_share(gauge: dict | None) -> str:
    line = ""
    if gauge and gauge.get("regime"):
        line = (f"\nRight now the gauge reads <b>{esc(gauge['regime'])}</b> "
                f"at {gauge.get('index', '?')}/100.")
    return ("<b>Know someone who watches money markets?</b>\n\n"
            "Forward this desk to them. Free, open-source state estimation "
            "for dollar funding stress, built from official published data, "
            f"with the evidence organized and hypotheses tracked.{line}\n\n"
            f"Tap Share below, or send them {BOT_URL}")


def _clip(value, limit: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)].rstrip() + "..."


def fmt_welcome(index: list | None) -> str:
    """One-screen onboarding: live letter glance, then follow.

    The full command catalogue stays in HELP. A first response has one job:
    show today's letter and confirm the daily follow. Under 1200 characters.
    """
    lines = [
        "🌊 <b>Seiche | Dollar Funding Desk</b>",
        "Public US dollar-funding board. One daily letter at 11:30 UTC, "
        "plus state-change alerts. Research only.",
        "",
        "You are following the letter. /stop any time.",
        "",
    ]
    if isinstance(index, list) and index and isinstance(index[0], dict):
        letter = index[0]
        slug = letter.get("slug") or ""
        lines.extend([
            f"✉️ <b>Today's letter:</b> {esc(_clip(letter.get('title'), 160))}",
            esc(str(letter.get("date") or "")),
            esc(_clip(letter.get("summary"), 280)),
        ])
        if slug:
            lines.append(
                f"Read it: {SITE}/dispatches/{urllib.parse.quote(str(slug))}.md"
            )
    else:
        lines.append(
            f"Today's letter is on the board: {SITE}/dispatches/"
        )
    lines.extend([
        "",
        "Try /funding or /trend SOFR. /menu opens the tools; /community opens discussions.",
        "/help lists commands; /stop unsubscribes.",
        "",
        "<i>Public data. Research context only, not investment advice.</i>",
    ])
    text = "\n".join(lines)
    if len(text) > 1200:
        text = text[:1197].rstrip() + "..."
    return text


def record_lead(chat_id: int, ref: str) -> None:
    path = _state_path("leads.jsonl")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": utcnow().isoformat(timespec="seconds"),
                             "chat_id": chat_id, "ref": ref},
                            sort_keys=True) + "\n")


def _delete_mapping_key(name: str, key: str) -> int:
    """Remove one attributable key without repairing malformed state."""
    path = _state_path(name)
    try:
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return 0
    if not isinstance(state, dict) or key not in state:
        return 0
    state.pop(key)
    save_state(name, state)
    return 1


def _delete_jsonl_rows(name: str, matches) -> int:
    """Atomically filter attributable rows and preserve every other byte."""
    path = _state_path(name)
    try:
        with open(path, "rb") as fh:
            rows = fh.readlines()
    except FileNotFoundError:
        return 0

    removed = 0
    kept: list[bytes] = []
    for raw_row in rows:
        try:
            row = json.loads(raw_row)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
            kept.append(raw_row)
            continue
        if isinstance(row, dict) and matches(row):
            removed += 1
        else:
            kept.append(raw_row)
    if not removed:
        return 0

    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    try:
        for raw_row in kept:
            os.write(fd, raw_row)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    return removed


def delete_chat_data(chat_id: int) -> dict[str, int]:
    """Delete every bot-owned record that can be tied to this private chat."""
    key = str(chat_id)
    actor = _actor_hash(chat_id)

    def lead_matches(row: dict) -> bool:
        stored = row.get("chat_id")
        return (
            isinstance(stored, (int, str))
            and not isinstance(stored, bool)
            and str(stored) == key
        )

    return {
        "subscriber_records": _delete_mapping_key("subscribers.json", key),
        "rate_limit_records": _delete_mapping_key("ask_rate.json", key),
        "attribution_records": _delete_mapping_key(
            "start_attribution.json", actor
        ),
        "referral_records": _delete_jsonl_rows("leads.jsonl", lead_matches),
        "analytics_records": _delete_jsonl_rows(
            "events.jsonl", lambda row: row.get("actor") == actor
        ),
    }


def _record_first_open(chat_id: int, ref: str = "") -> bool:
    """Persist first-touch attribution without duplicating acquisition rows."""
    opens = load_state("start_attribution.json", {})
    if not isinstance(opens, dict):
        opens = {}
    actor = _actor_hash(chat_id)
    record = opens.get(actor)
    first = not isinstance(record, dict)
    if first:
        opens[actor] = {"since": _iso(), "ref": ref or None}
        save_state("start_attribution.json", opens)
        if ref:
            record_lead(chat_id, ref)
        growth_event("start", chat_id, ref=ref or "direct")
    elif ref and not record.get("ref"):
        record["ref"] = ref
        save_state("start_attribution.json", opens)
        record_lead(chat_id, ref)
        growth_event("attribution", chat_id, ref=ref)
    return first


def _record_activation(chat_id: int, command: str) -> bool:
    """Record the first useful action and exact elapsed return-day buckets."""
    opens = load_state("start_attribution.json", {})
    if not isinstance(opens, dict):
        return False
    actor = _actor_hash(chat_id)
    record = opens.get(actor)
    if not isinstance(record, dict):
        return False

    current = utcnow()
    action = command.lstrip("/")
    activated = not record.get("activated_at")
    if activated:
        record["activated_at"] = _iso(current)
        record["activation"] = action

    day_index: int | None = None
    try:
        opened_at = datetime.fromisoformat(
            str(record.get("since") or "").replace("Z", "+00:00")
        )
        if opened_at.tzinfo is None:
            raise ValueError("first-open timestamp has no timezone")
        elapsed_seconds = max(0.0, (current - opened_at).total_seconds())
        candidate = int(elapsed_seconds // (24 * 60 * 60))
        if candidate <= RETENTION_TRACK_DAYS:
            day_index = candidate
    except (TypeError, ValueError):
        pass

    stored_days = record.get("active_days")
    active_days = (
        {
            raw for raw in stored_days
            if isinstance(raw, int) and not isinstance(raw, bool)
            and 0 <= raw <= RETENTION_TRACK_DAYS
        }
        if isinstance(stored_days, list)
        else set()
    )
    day_recorded = day_index is not None and day_index not in active_days
    if day_recorded:
        active_days.add(day_index)
        record["active_days"] = sorted(active_days)

    if activated or day_recorded:
        # This state is authoritative for retention. Persist before the event
        # append so a retry cannot inflate a return-day cohort.
        save_state("start_attribution.json", opens)
    if activated:
        growth_event(
            "activation",
            chat_id,
            ref=record.get("ref") or "direct",
            action=action,
        )
    if day_recorded:
        growth_event(
            "active_day",
            chat_id,
            ref=record.get("ref") or "direct",
            action=action,
            day_index=day_index,
        )
    return activated


def _safe_record_first_open(chat_id: int, ref: str = "") -> bool:
    """Keep optional growth storage failures out of the delivery path."""
    try:
        return _record_first_open(chat_id, ref)
    except OSError as exc:
        print(f"growth: cannot record first open ({exc})", file=sys.stderr)
        return False


def _safe_record_activation(chat_id: int, command: str) -> bool:
    """Keep optional activation storage failures out of the reply path."""
    try:
        return _record_activation(chat_id, command)
    except OSError as exc:
        print(f"growth: cannot record activation ({exc})", file=sys.stderr)
        return False


HELP += '\n\n/menu: research workflows · /funding: dated funding changes · /trend SOFR: source history · /community: discussion · /settings: delivery controls'




# Static discovery only: no subscriptions, data enrollment, market reads or orders.
AGENT_GUIDE_REPLIES = {
    '/agents': """Build with the LiquiLens evidence platform

Connect hosted MCP and REST tools for institution evidence, funding, market liquidity, China/public-source research and public economic context.

1. Open https://agents.seiche.info/connect
2. Choose a product and copy its connection and first task.
3. Ask for source dates, missing inputs and evidence limits.

Example: Review dollar funding, a covered bank and BTC exit liquidity as separate findings; identify what is stale or unavailable.

Public research tools need no account. Optional private workspaces support agent collaboration. Client/model costs and fair-use limits may apply.

Use this as evidence infrastructure for research, monitoring and human review. These tools do not authorize credit, execute trades, move funds or promise returns.

/updates: recent upgrades
/data: participation and source rights""",
    '/updates': """Product update | 18 October 2026

AVAILABLE: hosted MCP/API connections for AI agents; bank-filing monitoring; dated funding context and exact source metrics; size-specific exit-liquidity research; persistent clients and source-status streams.

WORKFLOW KIT: recurring research hooks, saved comparisons, usefulness feedback, linked outcomes and optional delivery, with Python, LangGraph and AI SDK examples. Follow the current workflow guide and its version requirements.

ECONOMIC CONTEXT: Wake adds aggregate AI-usage and retail-commerce observations. These describe their source coverage, not identified buyers or completed agent trades.

PAPER RESEARCH: controlled rehearsals and Riptide paper records support review. These tools do not place live orders or establish profitability.

Connect: https://agents.seiche.info/connect
Workflow guide: https://github.com/beepboop2025/financial-evidence-skills/blob/main/docs/start/agent-workflows.md

/data: current participation and source-rights rules.""",
    '/data': """Agent data | choice, provenance and permissions

Public tools work without contributing data. Joining a Telegram group or opening these guides does not enroll you in data sharing.

The workspace participation contract supports owner-enabled, structured task and outcome reports. They are self-reported, not proof of trades or purchases. Active reports can be withdrawn and erased under that contract.

Public-source observations and Wake's aggregate AI-usage/retail context retain their coverage limits. Source access does not grant training or resale rights. Private evidence, research training, commercial training and publication require their own permission and review.

Use the documented workspace controls for participation. Do not submit prompts, private chats, portfolios, transaction details or credentials in these groups.

Participation contract: https://agents.seiche.info/v1/participation/contract
Learning and permission guide: https://github.com/beepboop2025/financial-evidence-skills/blob/main/docs/start/learning.md""",
}
AGENT_GUIDE_KEYBOARD = [
    [
        {
            "text": "Connect an AI agent",
            "url": "https://agents.seiche.info/connect"
        },
        {
            "text": "Try a workflow",
            "url": "https://beepboop2025.github.io/financial-evidence-skills/start/workflows.html"
        }
    ],
    [
        {
            "text": "Data participation rules",
            "url": "https://agents.seiche.info/v1/participation/contract"
        },
        {
            "text": "Workflow source guide",
            "url": "https://github.com/beepboop2025/financial-evidence-skills/blob/main/docs/start/agent-workflows.md"
        }
    ]
]


HELP += "\n\nAI-agent platform: /agents\nRecent upgrades: /updates\nData participation and rights: /data"

def handle(chat_id: int, text: str, chat_type: str = "private") -> None:
    raw_cmd, _, arg = text.strip().partition(" ")
    cmd, _, suffix = raw_cmd.partition("@")
    cmd = cmd.lower()
    if suffix and suffix.lower() != BOT_USERNAME:
        return   # addressed to another bot in a shared group — not ours
    # A plain question in a private chat IS /ask — the desk answers,
    # grounded in the live board. Groups keep command-only discipline:
    # non-command group chatter gets silence, never a help wall.
    guide_command = cmd
    if cmd == "/start" and arg.strip() in {
        "tool_agents", "tool_updates", "tool_data",
    }:
        guide_command = "/" + arg.strip()[5:]
    if guide_command in AGENT_GUIDE_REPLIES:
        send(chat_id, AGENT_GUIDE_REPLIES[guide_command], AGENT_GUIDE_KEYBOARD)
        return
    if not cmd.startswith("/"):
        if chat_type == "private" and text.strip():
            cmd, arg = "/ask", text.strip()
        else:
            return
    # A shared chat has one chat_id but many people who can issue commands.
    # Subscription mutations therefore belong in a one-person private chat;
    # read-only desk commands continue through the normal group path below.
    if cmd in ("/start", "/stop", "/delete_me", "/settings") and chat_type != "private":
        send(chat_id, PRIVATE_SUBSCRIPTION_PROMPT,
             PRIVATE_SUBSCRIPTION_KEYBOARD)
        return
    if (
        cmd in ACTIVATION_COMMANDS
        and chat_type == "private"
        and (cmd != "/ask" or bool(arg.strip()))
    ):
        _safe_record_activation(chat_id, cmd)
    if cmd == "/start" and arg.strip() in {"tool_funding", "tool_menu"}:
        _safe_record_first_open(chat_id, arg.strip())
        handle(chat_id, "/funding" if arg.strip() == "tool_funding" else "/menu", chat_type)
        return
    if cmd == "/menu":
        send(chat_id, fmt_tools_menu(), keyboard_for("/menu"))
        return
    if cmd == "/community":
        send(chat_id, fmt_community(), community_keyboard())
        return
    if cmd == "/settings":
        following = str(chat_id) in load_state("subscribers.json", {})
        send(chat_id, "<b>Delivery settings</b>\n" + ("Following" if following else "Not following")
             + " the daily 11:30 UTC letter, state-change alerts and routed news. "
             "Use the buttons to follow or stop. Research tools remain available.", keyboard_for("/settings"))
        return
    if cmd == "/funding":
        topic = arg.strip().lower() or "overview"
        payload = research_get("/api/money-markets") if topic in FUNDING_GROUPS else None
        send(chat_id, fmt_funding(payload, topic), funding_keyboard())
        return
    if cmd == "/trend":
        series = arg.strip().upper() or "SOFR"
        if series not in TREND_SERIES:
            send(chat_id, "Use /trend followed by: " + ", ".join(sorted(TREND_SERIES)), funding_keyboard())
        else:
            send(chat_id, fmt_series_trend(research_get("/api/series/" + series + "?n=20"), series), funding_keyboard())
        return
    if cmd == "/start":
        ref = arg.strip() if REF_RE.fullmatch(arg.strip()) else ""
        _safe_record_first_open(chat_id, ref)
        subs = load_state("subscribers.json", {})
        subs[str(chat_id)] = {"since": utcnow().isoformat(timespec="seconds")}
        save_state("subscribers.json", subs)
        # t.me/seiche_desk_bot?start=ref_x arrives as "/start ref_x".
        # The private-chat guard above makes both the subscription and its
        # acquisition ref attributable to one person rather than a room.
        send(chat_id,
             fmt_welcome(board_get(f"{SITE}/dispatches/index.json")),
             keyboard_for("/start"))
    elif cmd == "/research":
        topic = arg.strip().lower() or "all"
        if topic not in RESEARCH_TOPICS:
            send(chat_id, "Use /research followed by: " + ", ".join(RESEARCH_TOPICS))
        else:
            send(chat_id, fmt_research_network(read_research_network({"topic": topic, "limit": 5})))
    elif cmd == "/stop":
        subs = load_state("subscribers.json", {})
        subs.pop(str(chat_id), None)
        save_state("subscribers.json", subs)
        send(chat_id, "Unsubscribed. This stops the daily letter and "
                      "state-change alerts. /start follows the letter again "
                      "any time.")
    elif cmd == "/privacy":
        send(chat_id, PRIVACY, keyboard_for("/privacy"))
    elif cmd == "/delete_me":
        removed = delete_chat_data(chat_id)
        send(
            chat_id,
            "Deleted this bot's stored records for this private chat: "
            f"subscriptions={removed['subscriber_records']}, "
            f"rate_limits={removed['rate_limit_records']}, "
            f"attribution={removed['attribution_records']}, "
            f"referrals={removed['referral_records']}, "
            f"analytics={removed['analytics_records']}. Telegram and the "
            "Seiche API may retain their own message or request-log copies.",
            keyboard_for("/privacy"),
        )
    elif cmd == "/help":
        send(chat_id, HELP, keyboard_for("/help"))
    elif cmd == "/now":
        gauge = api_get("/api/gauge")
        gauge_history_append(gauge)
        send(chat_id, fmt_now(gauge, api_get("/api/public")),
             keyboard_for("/now"))
    elif cmd == "/snap":
        gauge = api_get("/api/gauge")
        gauge_history_append(gauge)
        png = None
        try:
            png = render_snap_card(gauge)
        except Exception as exc:   # a card render falls to text, never silence
            print(f"snap render failed: {exc}", file=sys.stderr)
        caption = ""
        if gauge:
            caption = (f"{_regime_icon(gauge.get('regime'))} "
                       f"<b>{esc(gauge.get('regime'))}</b> "
                       f"{gauge.get('index')}/100 · free public data · "
                       "seiche.info")
        if not (png and send_photo(chat_id, png, caption, keyboard_for("/snap"))):
            send(chat_id, fmt_snap(gauge, api_get("/api/public")),
                 keyboard_for("/snap"))
    elif cmd == "/odds":
        send(chat_id, fmt_odds(api_get("/api/overview")), keyboard_for("/odds"))
    elif cmd == "/turns":
        send(chat_id, fmt_turns(api_get("/api/gauge"), api_get("/api/overview")),
             keyboard_for("/turns"))
    elif cmd == "/oil":
        send(chat_id, fmt_oil(api_get("/api/oil-funding")), keyboard_for("/oil"))
    elif cmd == "/estuary":
        send(chat_id, fmt_estuary(api_get("/api/estuary")),
             keyboard_for("/estuary"))
    elif cmd == "/atlas":
        send(chat_id, ATLAS_CARD, keyboard_for("/atlas"))
    elif cmd == "/china":
        send(chat_id,
             fmt_china_macro(
                 api_get("/api/v2/world-markets?section=china_macro")
             ),
             keyboard_for("/china"))
    elif cmd == "/analogs":
        send(chat_id, fmt_analogs(api_get("/api/wrecks")), keyboard_for("/analogs"))
    elif cmd == "/proof":
        send(chat_id, fmt_proof(api_get("/api/public")), keyboard_for("/proof"))
    elif cmd == "/letter":
        send(chat_id, fmt_letter(board_get(f"{SITE}/dispatches/index.json")),
             keyboard_for("/letter"))
    elif cmd == "/article":
        send(chat_id, fmt_article(board_get(ARTICLE_FEED_URL)),
             keyboard_for("/article"))
    elif cmd == "/institutions":
        send(chat_id, fmt_institutions(ll_get("/failure-radar/board")), keyboard_for("/institutions"))
    elif cmd == "/tandem":
        send(chat_id, fmt_tandem(api_get("/api/gauge"), ll_get("/failure-radar/board")),
             keyboard_for("/tandem"))
    elif cmd == "/ask":
        if not arg.strip():
            send(chat_id, "Usage: /ask <question>, e.g. /ask why is the regime "
                          "STRAIN? (Or just type your question, no slash.)")
        else:
            allowed, retry_after = ask_quota(chat_id)
            if not allowed:
                send(chat_id, fmt_ask_throttled(retry_after),
                     keyboard_for("/ask"))
            else:
                send(chat_id, fmt_ask(ask_desk(arg.strip())),
                     keyboard_for("/ask"))
    elif cmd == "/share":
        record_lead(chat_id, "share-open")
        send(chat_id, fmt_share(api_get("/api/gauge")), keyboard_for("/share"))
    elif cmd == "/where":
        send(chat_id, WHERE_CARD, keyboard_for("/where"))
    else:
        send(chat_id, HELP)


_INLINE_TTL_S = 60
_inline_cache: dict = {"ts": 0.0, "data": None}


def _inline_payload() -> tuple:
    """Inline queries fire on every keystroke; one board fetch per minute is
    plenty. (gauge, pub, overview), cached in-process."""
    now = time.time()
    if _inline_cache["data"] is not None and now - _inline_cache["ts"] < _INLINE_TTL_S:
        return _inline_cache["data"]
    gauge = api_get("/api/gauge")
    gauge_history_append(gauge)
    data = (gauge, api_get("/api/public"), api_get("/api/overview"))
    _inline_cache.update(ts=now, data=data)
    return data


def answer_inline(iq: dict) -> None:
    """Inline mode: @seiche_desk_bot in any chat drops a live card there.
    The article list is the desk's shareable surfaces; the query filters by
    title. (Enable inline mode for the bot in BotFather once.)"""
    gauge, pub, overview = _inline_payload()
    regime = esc((gauge or {}).get("regime", "?"))
    idx = (gauge or {}).get("index", "?")
    cards = [
        ("snap", f"Gauge card: {regime} {idx}/100",
         "The forwardable monospace card", fmt_snap(gauge, pub)),
        ("now", f"Gauge now: {regime} {idx}/100",
         "Regime, composite, the Tell", fmt_now(gauge, pub)),
        ("odds", "Forward event odds",
         "Navigator: P(event, 5bd) with caveats", fmt_odds(overview)),
        ("proof", "The PROOF scoreboard",
         "The backtest, misses included", fmt_proof(pub)),
    ]
    q = (iq.get("query") or "").strip().lower()
    results = []
    for rid, title, desc, body in cards:
        if q and q not in title.lower() and q not in rid:
            continue
        results.append({
            "type": "article", "id": rid, "title": title, "description": desc,
            "input_message_content": {
                "message_text": body[:4000], "parse_mode": "HTML",
                "disable_web_page_preview": True},
        })
    tg_call("answerInlineQuery", {
        "inline_query_id": iq["id"], "results": results or [],
        "cache_time": 120, "is_personal": False})


def poll_loop() -> None:
    offset = load_state("offset.json", 0)
    print(f"Seiche bot polling (api={API})")
    fails = 0
    while True:
        res = tg_call("getUpdates", {"timeout": POLL_TIMEOUT, "offset": offset,
                                     "allowed_updates": ["message",
                                                         "callback_query",
                                                         "inline_query"]})
        if not res or not res.get("ok"):
            code = (res or {}).get("error_code")
            if code == 401:
                # a revoked token never comes back — die loudly so systemd's
                # restart limit surfaces a FAILED unit instead of a zombie
                sys.exit("Telegram rejected the token (401): "
                         "check SEICHE_BOT_TOKEN")
            if code == 409:
                print("another getUpdates consumer is live (409); "
                      "backing off 60s", file=sys.stderr)
                time.sleep(60)
                continue
            fails = min(fails + 1, 7)
            time.sleep(min(5 * 2 ** (fails - 1), 300))
            continue
        fails = 0
        for u in res.get("result", []):
            offset = max(offset, u["update_id"] + 1)
            iq = u.get("inline_query")
            if iq:
                try:
                    answer_inline(iq)
                except Exception as exc:   # one bad update must not kill the loop
                    print(f"inline failed: {exc}", file=sys.stderr)
                continue
            cb = u.get("callback_query")
            if cb:
                # a button tap IS a command: same handler path
                tg_call("answerCallbackQuery", {"callback_query_id": cb["id"]})
                msg = {"text": cb.get("data") or "",
                       "chat": (cb.get("message") or {}).get("chat") or {}}
            else:
                msg = u.get("message") or {}
            text = msg.get("text")
            chat_o = msg.get("chat") or {}
            text_type = chat_o.get("type") or "private"
            chat = chat_o.get("id")
            if text and chat:
                try:
                    handle(chat, text, text_type)
                except Exception as exc:   # one bad update must not kill the loop
                    print(f"handle failed: {exc}", file=sys.stderr)
        save_offset(offset)


def run_letter() -> None:
    subs = load_state("subscribers.json", {})
    text = fmt_daily_letter()
    # Publish BEFORE the subscriber check. The channel is the top of the
    # funnel, so it has to work at zero subscribers; gating it behind a
    # non-empty subscriber list would silence it exactly when it matters most.
    published = post_channel(
        fmt_channel_letter(), "lab_letter", lab_card_keyboard("lab_letter"))
    if not subs:
        print(f"no subscribers yet; letter published to channel={published}")
        return
    subscriber_keyboard = _discussion_keyboard(None, published)
    n = (_send_all(subs, text, subscriber_keyboard) if subscriber_keyboard
         else _send_all(subs, text))
    print(f"letter sent to {n} subscriber(s), published to channel={published}")


def run_tandem() -> None:
    """Labeled Seiche + LiquiLens check. Message subscribers ONLY when
    either named read changes. First run (no prior snapshot) stays silent.
    Never a fused class. The public channel is not a tandem surface."""
    gauge = api_get("/api/gauge")
    board = ll_get("/failure-radar/board")
    reads = _tandem_reads(gauge, board)
    if reads is None:
        print("tandem: a desk did not answer; no state change recorded")
        return
    prev = load_state("tandem_reads.json", None)
    save_state("tandem_reads.json", reads)
    if not isinstance(prev, dict) or prev == reads:
        print(f"tandem: {reads} (unchanged); nothing sent")
        return
    head = "<b>Cross-desk change.</b> Independent labeled reads below."
    text = head + "\n\n" + fmt_tandem(gauge, board)
    # The public channel is the funding desk. Tandem stays a subscriber DM.
    subs = load_state("subscribers.json", {})
    n = _send_all(subs, text)
    print(f"tandem: {prev} → {reads}, alerted {n} subscriber(s), "
          f"channel skipped")


ALERT_JUMP_PTS = 8          # composite move (points) worth an intraday ping
ALERT_COOLDOWN_S = 2 * 3600  # min gap between non-escalating pings
ALERT_DWELL_SCANS = 2        # scans a de-escalation must hold before it pings


def _alert_decision(state: dict, gauge: dict, now_ts: float) -> tuple[list[str], dict]:
    """Pure: what to ping, given the prior alert state and the live gauge.

    Escalations (regime level rising) ping immediately. De-escalations and
    re-crossings must HOLD for ALERT_DWELL_SCANS consecutive scans and clear
    a 2h cooldown, so a composite hovering at a regime boundary can never
    turn the 30-min timer into spam. Flips are judged against the last
    reading actually ANNOUNCED, not the last scan — oscillation A→B→A→B
    therefore dedupes to at most one ping per side per cooldown.

    State: seen {regime,index} last scan (jump baseline) · alerted
    {regime,index,ts} last announced · pending {regime,n} dwell counter."""
    regime, index = gauge.get("regime"), gauge.get("index")
    alerted = state.get("alerted") or {}
    seen = state.get("seen") or {}
    pending = state.get("pending") or {}
    new_state = {"seen": {"regime": regime, "index": index},
                 "alerted": alerted, "pending": {}}
    if not alerted:
        new_state["alerted"] = {"regime": regime, "index": index, "ts": now_ts}
        return [], new_state

    lines: list[str] = []
    cooled = now_ts - float(alerted.get("ts") or 0) >= ALERT_COOLDOWN_S
    if regime is not None and regime != alerted.get("regime"):
        n = pending.get("n", 0) + 1 if pending.get("regime") == regime else 1
        escalating = ((_plumb_level(regime) or 0)
                      > (_plumb_level(alerted.get("regime")) or 0))
        if escalating or (n >= ALERT_DWELL_SCANS and cooled):
            lines.append(f"{_regime_icon(regime)} Regime flip: "
                         f"<b>{esc(alerted.get('regime'))} → {esc(regime)}</b> "
                         f"(composite {index}/100)")
        else:
            new_state["pending"] = {"regime": regime, "n": n}
    # the jump detector only speaks when the regime is stable — a move that
    # comes WITH a flip is the flip's story (held to the same dwell rules)
    if not lines and regime == alerted.get("regime"):
        try:
            jump = float(index) - float(seen.get("index"))
            drift = float(index) - float(alerted.get("index"))
        except (TypeError, ValueError):
            jump = drift = 0.0
        if abs(jump) >= ALERT_JUMP_PTS and abs(drift) >= ALERT_JUMP_PTS and cooled:
            lines.append(f"⚡ Composite moved <b>{jump:+.0f} points</b> since "
                         f"the last scan, to {index}/100 ({esc(regime)})")
    return lines, new_state


def run_alert_scan() -> None:
    """Between-letter flip detector (systemd timer, ~30min). Decision logic
    in _alert_decision (hysteresis: dwell + cooldown, escalations immediate);
    the announced-state marker advances only after delivery succeeds, so a
    network blip retries next scan instead of swallowing the alert. Also
    accrues the daily gauge history the sparklines read."""
    gauge = api_get("/api/gauge")
    if not gauge or gauge.get("index") is None:
        print("alert-scan: gauge did not answer; no state change recorded")
        return
    gauge_history_append(gauge)
    state = load_state("alert_state.json", {})
    if state and "seen" not in state:   # migrate the flat pre-hysteresis format
        state = {"seen": {k: state.get(k) for k in ("regime", "index")},
                 "alerted": {"regime": state.get("regime"),
                             "index": state.get("index"), "ts": 0.0},
                 "pending": {}}
    lines, new_state = _alert_decision(state, gauge, time.time())
    if not lines:
        save_state("alert_state.json", new_state)
        print("alert-scan: no changes")
        return
    text = "🌊 <b>Seiche alert</b>\n\n" + "\n".join(lines) + \
           "\n\n/now for the full gauge · /turns for what's on the calendar"
    published = post_channel(text, "lab_alert")
    subs = load_state("subscribers.json", {})
    subscriber_keyboard = _discussion_keyboard(keyboard_for("/now"), published)
    delivered = _send_all(subs, text, subscriber_keyboard) if subs else 0
    if delivered or not subs:
        new_state["alerted"] = {"regime": gauge.get("regime"),
                                "index": gauge.get("index"), "ts": time.time()}
        new_state["pending"] = {}
    save_state("alert_state.json", new_state)
    print(f"alert-scan: {len(lines)} change(s), alerted {delivered} "
          f"subscriber(s), published to channel={published}")


BOT_DISPLAY_NAME = "Seiche | Dollar Funding Desk"
BOT_SHORT_DESCRIPTION = "Dollar-funding evidence for people and AI agents. Dated rates, source histories and MCP. Research only."
BOT_DESCRIPTION = "Funding and money-market evidence for people and AI agents. /funding reads dated rates and cash buffers; /trend follows source history. /agents connects MCP/API workflows; /updates shows new capabilities; /data explains participation and source rights. Public research needs no account. /start follows the 11:30 UTC letter and state-change alerts; /stop unsubscribes. Research context, no trade execution. https://agents.seiche.info/connect"
BOT_COMMANDS = [
    {"command": "agents", "description": "Connect AI agents to the evidence platform"},
    {"command": "updates", "description": "Recent upgrades and available research tools"},
    {"command": "data", "description": "Optional agent data: permissions and limits"},
    {"command": "menu", "description": "Choose a funding research workflow"},
    {"command": "funding", "description": "Dated rates, cash buffers and funding changes"},
    {"command": "trend", "description": "20 published observations: /trend SOFR"},
    {"command": "community", "description": "Join discussions or share a useful tool"},
    {"command": "settings", "description": "Your private delivery status and controls"},
    {"command": "research", "description": "Connected sources, funding, institutions and liquidity"},
    {"command": "now", "description": "The gauge: regime, composite, the Tell"},
    {"command": "snap", "description": "The forwardable gauge card"},
    {"command": "ask", "description": "Desk assistant: /ask why STRAIN?"},
    {"command": "letter", "description": "Today's dispatch"},
    {"command": "tandem", "description": "Labeled Seiche and LiquiLens reads"},
    {"command": "atlas", "description": "Global Money Market Atlas pages and API"},
    {"command": "china", "description": "China macro evidence identities; no values"},
    {"command": "where", "description": "The three public desks"},
    {"command": "privacy", "description": "What the bot stores and where questions travel"},
    {"command": "delete_me", "description": "Delete your attributable bot records"},
    {"command": "help", "description": "Full command list and desk guide"},
    {"command": "start", "description": "Follow privately: daily 11:30 UTC letter + state-change alerts"},
    {"command": "stop", "description": "Unsubscribe in private chat"},
]


class TelegramSetupError(RuntimeError):
    """Telegram rejected or failed to acknowledge bot profile setup."""


def _telegram_text_units(value: str) -> int:
    """Bot API text limits are measured in UTF-16 code units."""
    return len(value.encode("utf-16-le")) // 2


def _validate_setup_metadata() -> None:
    fields = (
        ("name", BOT_DISPLAY_NAME, 1, 64),
        ("short_description", BOT_SHORT_DESCRIPTION, 0, 120),
        ("description", BOT_DESCRIPTION, 0, 512),
    )
    for label, value, minimum, maximum in fields:
        units = _telegram_text_units(value)
        if not minimum <= units <= maximum:
            raise ValueError(
                f"Telegram {label} must be {minimum}..{maximum} UTF-16 units; "
                f"got {units}"
            )
    if not 1 <= len(BOT_COMMANDS) <= 100:
        raise ValueError("Telegram command menu must contain 1..100 commands")
    for entry in BOT_COMMANDS:
        command = entry["command"]
        description = entry["description"]
        if (not 1 <= len(command) <= 32
                or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_"
                       for c in command)):
            raise ValueError(f"invalid Telegram command: {command!r}")
        units = _telegram_text_units(description)
        if not 1 <= units <= 256:
            raise ValueError(
                f"Telegram /{command} description must be 1..256 UTF-16 units; "
                f"got {units}"
            )


def _checked_setup_call(method: str, payload: dict) -> dict:
    response = tg_call(method, payload)
    if not isinstance(response, dict) or response.get("ok") is not True:
        code = response.get("error_code") if isinstance(response, dict) else None
        detail = response.get("description") if isinstance(response, dict) else None
        raise TelegramSetupError(
            f"Telegram {method} failed"
            f" ({code if code is not None else 'no response'}): "
            f"{detail or 'no description'}"
        )
    result = response.get("result")
    if method == "getMe":
        if not isinstance(result, dict):
            raise TelegramSetupError("Telegram getMe returned no bot profile")
    elif result is not True:
        raise TelegramSetupError(
            f"Telegram {method} returned an unexpected success payload"
        )
    return response


def run_setup() -> None:
    _validate_setup_metadata()
    _checked_setup_call("setMyName", {"name": BOT_DISPLAY_NAME})
    _checked_setup_call("setMyCommands", {"commands": BOT_COMMANDS})
    _checked_setup_call(
        "setMyShortDescription",
        {"short_description": BOT_SHORT_DESCRIPTION},
    )
    _checked_setup_call("setMyDescription", {"description": BOT_DESCRIPTION})
    me = _checked_setup_call("getMe", {})
    print("setup done:", json.dumps(me["result"]))


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("SEICHE_BOT_TOKEN not set")
    if "--letter" in sys.argv:
        run_letter()
    elif "--tandem" in sys.argv:
        run_tandem()
    elif "--alert-scan" in sys.argv:
        run_alert_scan()
    elif "--setup" in sys.argv:
        run_setup()
    elif "--channel-profile" in sys.argv:
        set_channel_profile()
    else:
        poll_loop()
