"""Static HTML pages for Seiche's dispatches and daily articles.

The SPA renders dispatches at #dispatches/{slug}, which search engines cannot
index as separate pages. This module renders every dispatch to a standalone
HTML page with its own URL, canonical tag and Article JSON-LD, plus an archive
index page, and regenerates sitemap.xml. A letter that mostly repeats earlier
letters keeps its page but asks not to be indexed, and the sitemap leaves it out:

  frontend/public/dispatches/{slug}.html     one page per letter
  frontend/public/dispatches/index.html      the archive
  frontend/public/dispatches/feed.xml        Atom feed of the letters
  frontend/public/articles/{slug}/index.html one crawlable analytical article
  frontend/public/articles/index.html        daily article archive
  frontend/public/articles/feed.xml          Atom feed of articles
  frontend/public/sitemap.xml                public evidence pages + archives
  frontend/public/llms.txt                   llmstxt.org index for LLMs
  frontend/public/llms-full.txt              full text of every letter

Run at publish time (the generated pages are baked into the static build, not
committed):  PYTHONPATH=backend python -m seiche.dispatch_pages

Stdlib only, deterministic, fail-loud: a slug listed in index.json whose
markdown file is missing is an error, not a skipped page. The desk's forward
read (the .desk.md continuation — .paid.md on pre-rename history — free like
everything else) is rendered into the page so the full letter is crawlable.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

from seiche import family_shell

SITE = "https://seiche.info"


def _release_version() -> str:
    """The release these pages are built from: assemble.VERSION, read as text.

    This module stays stdlib only, so the constant is read rather than imported
    (seiche.assemble pulls in every engine). It is the same bare semver the MCP
    handshake serves, so the page can never name an older release than the one
    that rendered it.
    """
    source = (Path(__file__).resolve().parent / "assemble.py").read_text(encoding="utf-8")
    match = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', source, re.M)
    if not match:
        raise SystemExit("dispatch pages: assemble.VERSION is not a bare semver")
    return match.group(1)


RELEASE_VERSION = _release_version()
# Old letters carry HAS-PAID (pre open-access naming, gated nothing), new
# ones HAS-DESK; this renderer reads the whole archive so it accepts both.
MARKERS = ("<!--HAS-DESK-->", "<!--HAS-PAID-->")


def _strip_markers(md: str) -> str:
    for m in MARKERS:
        md = md.replace(m, "")
    return md


REPO_ROOT = Path(__file__).resolve().parents[2]

# Base site URLs that always belong in the sitemap, with their cadence.
BASE_URLS = [
    ("/questions/", "monthly", "0.8"),
    ("/questions/sofr-iorb-spread/", "monthly", "0.8"),
    ("/questions/why-sofr-above-iorb/", "monthly", "0.8"),
    ("/questions/are-bank-reserves-scarce/", "monthly", "0.8"),
    ("/", "daily", "1.0"),
    ("/developers", "monthly", "0.9"),
    ("/agents/quant/", "monthly", "0.9"),
    ("/gift-city/", "monthly", "0.9"),
    ("/use-cases", "monthly", "0.9"),
    ("/use-cases/money-market-research/", "monthly", "0.9"),
    ("/use-cases/capital-market-transmission/", "monthly", "0.9"),
    ("/use-cases/china-economy-evidence/", "monthly", "0.9"),
    ("/guide", "monthly", "0.8"),
    ("/methodology", "monthly", "0.8"),
    ("/skeptic", "monthly", "0.8"),
    ("/ampleness", "daily", "0.8"),
    ("/referee", "daily", "0.8"),
    ("/investigations/", "weekly", "0.9"),
    ("/investigations/the-282-billion-settlement-test/", "monthly", "0.8"),
    ("/markets/", "weekly", "0.9"),
    ("/markets/forex/", "daily", "0.9"),
    ("/markets/capital-markets/", "daily", "0.9"),
    ("/markets/china-macro/", "monthly", "0.9"),
    ("/money-markets/", "weekly", "0.9"),
    ("/datasets/direct-ofr/", "monthly", "0.8"),
    ("/articles/", "daily", "0.9"),
    ("/dispatches/", "daily", "0.8"),
    ("/support", "monthly", "0.5"),
    ("/privacy", "yearly", "0.2"),
    ("/terms", "yearly", "0.2"),
]

# A sitemap <lastmod> is never typed here. Each one repeats a date an artifact
# already states for that page's content:
#   - a dated letter or article: its index row;
#   - an archive page: the newest row of its own archive;
#   - a page rendered from the sealed snapshot: the snapshot's generated_at,
#     which the homepage publishes as og:updated_time and the ampleness page
#     prints as its board snapshot date;
#   - any other base page: the dateModified (else datePublished) that its own
#     JSON-LD declares under frontend/public.
# A page with no such artifact gets no <lastmod>. An absent date is honest; a
# borrowed or hand-copied one drifts, and crawlers then distrust every date.
SNAPSHOT_ROUTES = ("/", "/ampleness")
_JSONLD = re.compile(
    r"<script[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)


def _iso_date(value: object) -> str | None:
    """The calendar date of an ISO 8601 date or date-time string, else None."""
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value.strip()[:10]).isoformat()
    except ValueError:
        return None


def _newest_row_date(rows: list[dict]) -> str | None:
    """The newest valid date among an archive's index rows."""
    return max(filter(None, (_iso_date(row.get("date")) for row in rows)), default=None)


def _page_source(public_dir: Path, route: str) -> Path:
    """The file behind a clean URL: /x/ is x/index.html and /x is x.html."""
    relative = route.strip("/")
    if route.endswith("/"):
        return public_dir / relative / "index.html"
    return public_dir / f"{relative}.html"


def declared_lastmod(public_dir: Path, route: str) -> str | None:
    """The newest modification date a static page declares about itself.

    Only top-level JSON-LD entities count (the document itself, or each item
    of its @graph), so a hub that describes other pages never takes a child's
    date. dateModified wins over datePublished. A missing page, an unparsable
    block or an invalid date states nothing.
    """
    page = _page_source(public_dir, route)
    if not page.is_file():
        return None
    modified: list[str] = []
    published: list[str] = []
    for block in _JSONLD.findall(page.read_text(encoding="utf-8")):
        try:
            document = json.loads(block)
        except ValueError:
            continue
        entities: list[dict] = []
        for node in document if isinstance(document, list) else [document]:
            if isinstance(node, dict):
                entities.append(node)
                graph = node.get("@graph")
                if isinstance(graph, list):
                    entities.extend(item for item in graph if isinstance(item, dict))
        for entity in entities:
            for key, found in (("dateModified", modified), ("datePublished", published)):
                date = _iso_date(entity.get(key))
                if date:
                    found.append(date)
    dates = modified or published
    return max(dates) if dates else None


def snapshot_lastmod(public_dir: Path) -> str | None:
    """The date of the sealed snapshot that the board pages are rendered from.

    export_public.py writes data/overview.json before this step, and prerender
    stamps the same generated_at on the homepage. A render without a snapshot
    (local or test) dates nothing; a corrupt snapshot fails loud.
    """
    snapshot = public_dir / "data" / "overview.json"
    if not snapshot.is_file():
        return None
    data = json.loads(snapshot.read_text(encoding="utf-8"))
    return _iso_date(data.get("generated_at")) if isinstance(data, dict) else None


# A page states its own indexing decision in a robots meta tag: the share-card
# views always say noindex, and the referee says it while its inputs are
# withheld. The sitemap follows that statement instead of a list kept here.
_META_TAG = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_ROBOTS_NAME = re.compile(r"""\bname\s*=\s*["']?(?:robots|googlebot)["'\s>/]""", re.IGNORECASE)
_META_CONTENT = re.compile(r"""\bcontent\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
_SITEMAP_URL = re.compile(r"[ \t]*<url>\s*<loc>([^<]+)</loc>.*?</url>[ \t]*\n?", re.DOTALL)


def declares_noindex(page: Path) -> bool:
    """True when a page's own robots meta tag keeps it out of search indexes."""
    if not page.is_file():
        return False
    head = page.read_text(encoding="utf-8").split("</head>", 1)[0]
    for tag in _META_TAG.findall(head):
        content = _META_CONTENT.search(tag)
        if _ROBOTS_NAME.search(tag) and content:
            directives = {
                part.strip().lower() for part in (content.group(1) or content.group(2) or "").split(",")
            }
            if directives & {"noindex", "none"}:
                return True
    return False


def prune_unindexable(site_dir: Path) -> list[str]:
    """Drop each sitemap URL whose built page declares noindex.

    This runs over the finished site, after every page (the referee included)
    is rendered, so a page that publishes real content again returns to the
    sitemap by itself. Returns the dropped paths.
    """
    sitemap = site_dir / "sitemap.xml"
    if not sitemap.is_file():
        return []
    dropped: list[str] = []

    def keep(match: re.Match) -> str:
        route = html.unescape(match.group(1)).removeprefix(SITE)
        if route.startswith("/") and declares_noindex(_page_source(site_dir, route)):
            dropped.append(route)
            return ""
        return match.group(0)

    document = sitemap.read_text(encoding="utf-8")
    pruned = _SITEMAP_URL.sub(keep, document)
    if pruned != document:
        sitemap.write_text(pruned, encoding="utf-8")
    return dropped


def dispatch_path(slug: str) -> str:
    """Return the public clean URL while keeping the on-disk .html artifact."""
    return f"/dispatches/{slug}"


def article_path(slug: str) -> str:
    """Daily articles use directory URLs so every brand shares one shape."""
    return f"/articles/{slug}/"


# ---------------------------------------------------------------------------
# markdown -> HTML: the same subset the SPA's md.ts renders, plus tables
# (the desk's forward read carries an echoes table). Everything is escaped.
# ---------------------------------------------------------------------------
def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _inline(s: str) -> str:
    s = _esc(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)

    def _link(m: re.Match) -> str:
        text, url = m.group(1), m.group(2).strip()
        safe = url if re.match(r"^(https?:|mailto:|#|/)", url, re.I) else "#"
        return f'<a href="{safe}">{text}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link, s)


def _is_table_sep(line: str) -> bool:
    return bool(re.match(r"^\|[\s\-:|]+\|\s*$", line))


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def md_to_html(src: str) -> str:
    lines = src.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    in_list = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            close_list()
            buf: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + _esc("\n".join(buf)) + "</code></pre>")
            continue
        if re.match(r"^\s*$", line):
            close_list()
            i += 1
            continue
        # a table: a |...| line whose next line is the |---| separator
        if (
            line.lstrip().startswith("|")
            and i + 1 < len(lines)
            and _is_table_sep(lines[i + 1])
        ):
            close_list()
            head = _cells(line)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            out.append(
                "<table><thead><tr>"
                + "".join(f"<th>{_inline(c)}</th>" for c in head)
                + "</tr></thead><tbody>"
            )
            for r in rows:
                out.append(
                    "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>"
                )
            out.append("</tbody></table>")
            continue
        if re.match(r"^###\s+", line):
            close_list()
            out.append("<h3>" + _inline(re.sub(r"^###\s+", "", line)) + "</h3>")
            i += 1
            continue
        if re.match(r"^##\s+", line):
            close_list()
            out.append("<h2>" + _inline(re.sub(r"^##\s+", "", line)) + "</h2>")
            i += 1
            continue
        if re.match(r"^---\s*$", line):
            close_list()
            out.append("<hr />")
            i += 1
            continue
        if re.match(r"^>\s?", line):
            close_list()
            out.append(
                "<blockquote>" + _inline(re.sub(r"^>\s?", "", line)) + "</blockquote>"
            )
            i += 1
            continue
        if re.match(r"^[-*]\s+", line):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>" + _inline(re.sub(r"^[-*]\s+", "", line)) + "</li>")
            i += 1
            continue
        close_list()
        out.append("<p>" + _inline(line) + "</p>")
        i += 1
    close_list()
    return "\n".join(out)


# ---------------------------------------------------------------------------
# page chrome — Nocturne, self-contained, one <style> per page
# ---------------------------------------------------------------------------
_CSS = """
:root {
  --bg:#000000; --panel:#0b0d15; --panel-2:#11131d; --edge:#1c1f2b; --edge-2:#333748;
  --text:#edeef4; --dim:#9aa0b6; --faint:#787f95;
  --accent:#9c8fe8; --accent-soft:#bbaffe; --accent-deep:#453c72;
  --divider:rgba(237,238,244,0.16);
  --mono:"JetBrains Mono",ui-monospace,"SF Mono",Menlo,monospace;
  --display:"Inter",system-ui,-apple-system,sans-serif;
  color-scheme:dark;
}
* { box-sizing:border-box; margin:0; padding:0; }
body { background:var(--bg); color:var(--text); font-family:var(--display); font-size:15px;
       line-height:1.72; -webkit-font-smoothing:antialiased;
       max-width:720px; margin:0 auto; padding:36px 22px 80px; }
a { color:var(--accent-soft); text-decoration:none; }
a:hover { text-decoration:underline; }
.top { display:flex; align-items:baseline; justify-content:space-between; gap:14px; flex-wrap:wrap;
       padding-bottom:16px; border-bottom:1px solid var(--divider); }
.wordmark { font-weight:600; letter-spacing:.3em; font-size:17px; color:var(--text); }
.wordmark span { color:var(--accent-soft); }
.crumb { font-family:var(--mono); font-size:11px; color:var(--faint); }
.date { font-family:var(--mono); font-size:11px; letter-spacing:.1em; color:var(--accent-soft);
        text-transform:uppercase; margin-top:34px; }
h1 { font-size:clamp(26px,4.5vw,38px); font-weight:500; letter-spacing:-.02em; line-height:1.12;
     color:var(--text); margin:8px 0 10px; }
.lede { color:var(--dim); font-size:14.5px; max-width:64ch; margin-bottom:26px; }
.body h2 { font-size:19px; font-weight:500; color:var(--accent-soft); margin:30px 0 12px; }
.body h3 { font-size:15px; font-weight:500; color:var(--text); margin:22px 0 10px; }
.body p { margin:0 0 18px; }
.body strong { color:var(--text); font-weight:600; }
.body em { color:var(--dim); }
.body code { font-family:var(--mono); font-size:13px; background:var(--panel-2);
             padding:1px 5px; border-radius:5px; }
.body ul { margin:0 0 18px 20px; }
.body blockquote { border-left:2px solid var(--accent-deep); padding-left:14px; color:var(--dim); margin:0 0 18px; }
.body table { border-collapse:collapse; margin:0 0 18px; font-family:var(--mono); font-size:12.5px; }
.body th, .body td { border:1px solid var(--edge-2); padding:6px 12px; text-align:left; }
.body th { color:var(--accent-soft); font-weight:500; }
.body hr { border:0; border-top:1px solid var(--divider); margin:26px 0; }
.cards { display:grid; gap:14px; margin-top:26px; }
.card { display:block; background:var(--panel); border:1px solid var(--edge); border-radius:12px;
        padding:18px 20px; transition:border-color .2s; }
.card:hover { border-color:var(--accent-deep); text-decoration:none; }
.card-title { font-size:19px; font-weight:500; color:var(--text); margin:6px 0; line-height:1.25; }
.card-sum { color:var(--dim); font-size:13px; }
.read { margin-top:10px; font-size:11.5px; color:var(--accent-soft); letter-spacing:.05em; }
.foot { margin-top:52px; padding-top:18px; border-top:1px solid var(--divider);
        font-family:var(--mono); font-size:12px; color:var(--faint); line-height:2; }
"""

# The family header replaces the page's own masthead (SEICHE, articles, dispatches,
# live board), and the family faces replace the web fonts: the archive and letter pages
# carry the same shell as every other Seiche page (backend/seiche/family_shell.py).

# Cookieless aggregate page counts (Cloudflare Web Analytics); the site CSP in
# frontend/public/_headers whitelists exactly these two insights hosts.
_BEACON = (
    "<!-- Cloudflare Web Analytics -->"
    "<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' "
    'data-cf-beacon=\'{"token": "534f08f7270a4f4f9a9a10f90d723ca7"}\'></script>'
    "<!-- End Cloudflare Web Analytics -->"
    # The site's own cookieless page-count loader: the same tag as family_shell.WEB
    # (backend/tests/test_page_count_loader.py holds the two equal). It is
    # same-origin, so the site CSP needs nothing new for it.
    '<script src="/seiche-web.js" defer></script>'
)

_FOOTER = (
    '<div class="foot">Reported from the point-in-time live board; every number is '
    'checked against the article dossier and remains inspectable on the <a href="/">free board</a>. '
    'Seiche is free open source software (<a href="https://github.com/beepboop2025/seiche">AGPL-3.0-or-later, source</a>). '
    '<a href="/guide">Plain English guide</a> &middot; <a href="/support">Support</a> &middot; '
    "Not investment advice.</div>"
)


def _page(
    title: str,
    description: str,
    canonical_path: str,
    jsonld: dict,
    body: str,
    og_type: str = "article",
    extra_head: str = "",
) -> str:
    t, d = _esc(title), _esc(description)
    url = SITE + canonical_path
    body = body.replace("<h1>", f'<h1 id="{family_shell.SKIP_TARGET}">', 1)
    return f"""<!doctype html>
{family_shell.HTML_OPEN}
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<meta name="theme-color" content="#000000">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Seiche">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:image" content="{SITE}/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{SITE}/og.png">
{extra_head}<script type="application/ld+json">
{json.dumps(jsonld, indent=1)}
</script>
{family_shell.STYLE}<style>{_CSS}</style>
{_BEACON}
</head>
<body>
{family_shell.header(canonical_path)}
{body}
{_FOOTER}
{family_shell.CONTEXT}</body>
</html>
"""


def _letter_snippet(date: str, summary: str, limit: int = 160) -> str:
    """The letter's summary as a search result shows it.

    Two letters can carry the same reading, so the date leads. A long summary ends at one
    of its own clauses, never inside a figure; one without a clause to end at stays whole.
    """
    day = _iso_date(date)
    lead = f"{int(day[8:])} {dt.date.fromisoformat(day):%B %Y}: " if day else ""
    text = lead + summary.strip()
    if len(text) <= limit:
        return text
    cut = max(text.rfind("; ", len(lead), limit), text.rfind(". ", len(lead), limit))
    return text[:cut] + "." if cut > 0 else text


# A letter follows a fixed form, so most of its sentences already stand in an
# earlier letter beside other figures. Search engines treat such pages as copies
# and judge the whole site by them. A letter in which less than a fifth of the
# wording is new therefore asks not to be indexed. It stays online, in the
# archive and in the feeds. Figures are not wording, and only earlier letters
# count, so the answer for a published letter does not change later.
NEW_WORDING_FLOOR = 0.2
_RUN_OF_WORDS = 6


def _wording(text: str) -> set[tuple[str, ...]]:
    """Every run of six words in a row in a text, figures left out."""
    words = re.findall(r"[a-z]+", text.lower())
    return {
        tuple(words[i : i + _RUN_OF_WORDS])
        for i in range(len(words) - _RUN_OF_WORDS + 1)
    }


def repeats_earlier_letters(
    wording: set[tuple[str, ...]], earlier: set[tuple[str, ...]]
) -> bool:
    """True when less than a fifth of a letter's wording is new."""
    return len(wording - earlier) < NEW_WORDING_FLOOR * len(wording)


def render_letter_page(
    meta: dict, free_md: str, desk_md: str | None, *, repeated: bool = False
) -> str:
    slug = meta["slug"]
    date = meta["date"]
    tag = meta.get("tag", "")
    path = dispatch_path(slug)
    body_md = _strip_markers(free_md).strip()
    body_html = md_to_html(body_md)
    if desk_md:
        body_html += "\n" + md_to_html(desk_md.strip())
    jsonld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "@id": f"{SITE}{path}#article",
        "headline": meta["title"],
        "description": meta["summary"],
        "datePublished": date,
        "dateModified": date,
        "articleSection": "Daily dispatch",
        "author": {"@type": "Organization", "name": "Seiche", "url": SITE},
        "publisher": {"@type": "Organization", "name": "Seiche", "url": SITE},
        "mainEntityOfPage": {"@type": "WebPage", "@id": f"{SITE}{path}"},
        "isPartOf": {"@type": "WebSite", "@id": f"{SITE}/#website"},
        "image": f"{SITE}/og.png",
    }
    # The archive carries two series now; the byline says which one.
    kind = (
        "the Monday letter" if str(slug).endswith("-week-ahead") else "the daily letter"
    )
    inner = (
        f'<div class="date">{_esc(date)}{" &middot; " + _esc(tag) if tag else ""} &middot; {kind}</div>'
        f"<h1>{_esc(meta['title'])}</h1>"
        f'<p class="lede">{_esc(meta["summary"])}</p>'
        f'<div class="body">{body_html}</div>'
    )
    return _page(
        title=f"{meta['title']} · Seiche dispatch {date}",
        description=_letter_snippet(date, meta["summary"]),
        canonical_path=path,
        jsonld=jsonld,
        body=inner,
        extra_head=(
            ('<meta name="robots" content="noindex, follow">\n' if repeated else "")
            + f'<meta property="article:published_time" content="{_esc(date)}">\n'
            f'<link rel="alternate" type="text/markdown" href="/dispatches/{_esc(slug)}.md" title="This letter as markdown">\n'
            '<link rel="alternate" type="application/atom+xml" href="/dispatches/feed.xml" title="Seiche dispatches">\n'
        ),
    )


def render_archive(entries: list[dict]) -> str:
    cards = []
    for e in entries:
        cards.append(
            f'<a class="card" href="{dispatch_path(_esc(e["slug"]))}">'
            f'<div class="date" style="margin-top:0">{_esc(e["date"])}'
            f"{' &middot; ' + _esc(e['tag']) if e.get('tag') else ''}</div>"
            f'<div class="card-title">{_esc(e["title"])}</div>'
            f'<div class="card-sum">{_esc(e["summary"])}</div>'
            f'<div class="read">read the letter</div></a>'
        )
    jsonld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": f"{SITE}/dispatches/#archive",
        "name": "Seiche dispatches: the dated funding stress letter archive",
        "description": "Every dated letter the terminal has written, archived in full.",
        "isPartOf": {"@type": "WebSite", "@id": f"{SITE}/#website"},
        "hasPart": [
            {
                "@type": "Article",
                "headline": e["title"],
                "url": f"{SITE}{dispatch_path(e['slug'])}",
                "datePublished": e["date"],
            }
            for e in entries
        ],
    }
    intro = (
        "<h1>Dated letter archive</h1>"
        '<p class="lede">The dated letter on US money market plumbing, written from the same '
        "public evidence the board runs on. Each letter froze one reading of the board, led with a "
        "genuinely fresh print when one existed, and said what held when it did not. Every claim "
        "carries the number it stands on, and the misses stay beside the hits.</p>"
    )
    return _page(
        title="Dated letter archive · the Seiche funding stress letter",
        description=(
            "The archive of Seiche's dated letters on US money market plumbing: "
            "funding stress readings, the dates that matter, and the desk's forward read, "
            "written from free public data with every number checkable."
        ),
        canonical_path="/dispatches/",
        jsonld=jsonld,
        body=intro + f'<div class="cards">{"".join(cards)}</div>',
        og_type="website",
        extra_head='<link rel="alternate" type="application/atom+xml" href="/dispatches/feed.xml" title="Seiche dispatches">\n',
    )


def render_article_page(meta: dict, article_md: str) -> str:
    """Render one daily argument or historical replay as a first-class page."""
    slug = meta["slug"]
    date = meta["date"]
    path = article_path(slug)
    mode = str(meta.get("article_type") or "analysis").replace("_", " ")
    body_html = md_to_html(article_md.strip())
    jsonld = {
        "@context": "https://schema.org",
        "@type": "AnalysisNewsArticle",
        "@id": f"{SITE}{path}#article",
        "headline": meta["headline"],
        "description": meta["dek"],
        "datePublished": meta.get("published_at") or date,
        "dateModified": meta.get("published_at") or date,
        "articleSection": "Dollar funding analysis",
        "about": [
            {"@type": "Thing", "name": "US dollar funding markets"},
            {"@type": "Thing", "name": "Money market liquidity"},
        ],
        "isAccessibleForFree": True,
        "wordCount": meta.get("word_count"),
        "author": {"@type": "Organization", "name": "Seiche", "url": SITE},
        "publisher": {"@type": "Organization", "name": "Seiche", "url": SITE},
        "mainEntityOfPage": {"@type": "WebPage", "@id": f"{SITE}{path}"},
        "isPartOf": {"@type": "WebSite", "@id": f"{SITE}/#website"},
        "image": f"{SITE}/og.png",
    }
    inner = (
        f'<div class="date">{_esc(date)} &middot; {_esc(mode)} &middot; '
        f"{_esc(str(meta.get('word_count') or '?'))} words</div>"
        f"<h1>{_esc(meta['headline'])}</h1>"
        f'<p class="lede">{_esc(meta["dek"])}</p>'
        f'<div class="body">{body_html}</div>'
    )
    return _page(
        title=f"{meta['headline']} · Seiche",
        description=meta["dek"],
        canonical_path=path,
        jsonld=jsonld,
        body=inner,
        extra_head=(
            f'<meta property="article:published_time" content="{_esc(str(meta.get("published_at") or date))}">\n'
            f'<link rel="alternate" type="text/markdown" href="/articles/{_esc(slug)}.md" title="This article as markdown">\n'
            '<link rel="alternate" type="application/feed+json" href="/articles/feed.json" title="Seiche articles JSON Feed">\n'
            '<link rel="alternate" type="application/atom+xml" href="/articles/feed.xml" title="Seiche articles">\n'
        ),
    )


def render_article_archive(entries: list[dict]) -> str:
    cards = []
    for row in entries:
        mode = str(row.get("article_type") or "analysis").replace("_", " ")
        cards.append(
            f'<a class="card" href="{article_path(_esc(row["slug"]))}">'
            f'<div class="date" style="margin-top:0">{_esc(row["date"])} &middot; {_esc(mode)}</div>'
            f'<div class="card-title">{_esc(row["headline"])}</div>'
            f'<div class="card-sum">{_esc(row["dek"])}</div>'
            '<div class="read">read the analysis</div></a>'
        )
    jsonld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": f"{SITE}/articles/#archive",
        "name": "Seiche funding analysis archive",
        "description": (
            "Dated evidence-led articles: current analysis when the board "
            "changed materially, historical funding replays when it did not."
        ),
        "isPartOf": {"@type": "WebSite", "@id": f"{SITE}/#website"},
        "hasPart": [
            {
                "@type": "AnalysisNewsArticle",
                "headline": row["headline"],
                "url": f"{SITE}{article_path(row['slug'])}",
                "datePublished": row.get("published_at") or row["date"],
            }
            for row in entries
        ],
    }
    intro = (
        "<h1>Funding analysis archive</h1>"
        '<p class="lede">When the board found a material change, the article explained '
        "the mechanism, evidence, counter-case, and next test. When it did not, the "
        "desk opened one historical episode and showed what happened without manufacturing "
        "a breaking-news claim. Follow the system into LiquiLens for institution risk and "
        "Undertow for market exits.</p>"
    )
    return _page(
        title="Funding analysis archive · Seiche",
        description=(
            "The archive of evidence-led analysis of dollar funding plumbing, with historical "
            "replays on quiet days and explicit links to institution and market risk."
        ),
        canonical_path="/articles/",
        jsonld=jsonld,
        body=intro + f'<div class="cards">{"".join(cards)}</div>',
        og_type="website",
        extra_head=(
            '<link rel="alternate" type="application/feed+json" href="/articles/feed.json" title="Seiche articles JSON Feed">\n'
            '<link rel="alternate" type="application/atom+xml" href="/articles/feed.xml" title="Seiche articles">\n'
        ),
    )


def render_article_feed(entries: list[dict], bodies: dict[str, str]) -> str:
    newest = max(
        (row.get("published_at") or f"{row.get('date')}T00:00:00Z" for row in entries),
        default="",
    )
    items = []
    for row in entries[:50]:
        url = f"{SITE}{article_path(row['slug'])}"
        published = row.get("published_at") or f"{row['date']}T11:00:00Z"
        items.append(
            "  <entry>\n"
            f"    <title>{_esc(row['headline'])}</title>\n"
            f'    <link rel="alternate" type="text/html" href="{url}"/>\n'
            f"    <id>{url}</id>\n"
            f"    <published>{_esc(str(published))}</published>\n"
            f"    <updated>{_esc(str(published))}</updated>\n"
            f"    <summary>{_esc(row['dek'])}</summary>\n"
            f'    <category term="{_esc(str(row.get("article_type") or "analysis"))}"/>\n'
            f'    <content type="html">{_esc(bodies.get(row["slug"], ""))}</content>\n'
            "  </entry>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        "  <title>Seiche funding analysis archive</title>\n"
        "  <subtitle>Current funding analysis when the evidence moves; historical replay when it does not.</subtitle>\n"
        f'  <link rel="alternate" type="text/html" href="{SITE}/articles/"/>\n'
        f'  <link rel="self" type="application/atom+xml" href="{SITE}/articles/feed.xml"/>\n'
        f"  <id>{SITE}/articles/</id>\n"
        f"  <updated>{_esc(str(newest))}</updated>\n"
        f"  <author><name>Seiche</name><uri>{SITE}</uri></author>\n"
        + "\n".join(items)
        + "\n</feed>\n"
    )


def render_article_json_feed(
    entries: list[dict], texts: dict[str, str], metadata: dict[str, dict]
) -> str:
    """JSON Feed 1.1 view of the exact published article revisions.

    Atom remains the broad syndication surface. JSON Feed is the canonical
    machine contract used by the fleet's Telegram and MCP adapters because it
    preserves the full Markdown article and its publication receipt without
    asking either downstream surface to scrape HTML or regenerate prose.
    """
    items = []
    for row in entries[:50]:
        slug = row["slug"]
        meta = metadata.get(slug) or {}
        generation = meta.get("generation") or {}
        quality = meta.get("quality_gate") or {}
        url = f"{SITE}{article_path(slug)}"
        items.append(
            {
                "id": str(meta.get("id") or f"seiche:article:{slug}"),
                "url": url,
                "title": row["headline"],
                "summary": row["dek"],
                "content_text": texts.get(slug, ""),
                "date_published": str(
                    row.get("published_at") or f"{row['date']}T11:00:00Z"
                ),
                "tags": [
                    str(row.get("article_type") or "analysis"),
                    "funding liquidity",
                ],
                "_liquidity_lab": {
                    "schema": "liquidity-lab.editorial-item.v1",
                    "product": "seiche",
                    "article_type": row.get("article_type"),
                    "evidence_as_of": row.get("evidence_as_of"),
                    "word_count": row.get("word_count"),
                    "evidence_fingerprint": generation.get("dossier_sha256"),
                    "generation_mode": generation.get("mode"),
                    "quality_gate": {
                        "status": quality.get("status"),
                        "checks": list(quality.get("checks") or []),
                    },
                    "authority": {
                        "factual_authority": "published_article_only",
                        "training_allowed": False,
                    },
                },
            }
        )
    feed = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": "Seiche funding analysis archive",
        "home_page_url": f"{SITE}/articles/",
        "feed_url": f"{SITE}/articles/feed.json",
        "description": (
            "Current funding analysis when the evidence moves; historical "
            "replay when it does not."
        ),
        "authors": [{"name": "Seiche", "url": SITE}],
        "items": items,
    }
    return json.dumps(feed, indent=2, ensure_ascii=False) + "\n"


def render_feed(entries: list[dict], bodies: dict[str, str]) -> str:
    """Atom feed of the letters, full HTML content inline. AI search crawlers
    and aggregators consume feeds; the letters are small, so ship them whole."""
    newest = max((e.get("date", "") for e in entries), default="")
    items = []
    for e in entries[:50]:
        url = f"{SITE}{dispatch_path(e['slug'])}"
        items.append(
            "  <entry>\n"
            f"    <title>{_esc(e['title'])}</title>\n"
            f'    <link rel="alternate" type="text/html" href="{url}"/>\n'
            f"    <id>{url}</id>\n"
            f"    <published>{e['date']}T11:00:00Z</published>\n"
            f"    <updated>{e['date']}T11:00:00Z</updated>\n"
            f"    <summary>{_esc(e['summary'])}</summary>\n"
            f'    <content type="html">{_esc(bodies.get(e["slug"], ""))}</content>\n'
            "  </entry>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        "  <title>Seiche dispatches: the dated funding stress letter archive</title>\n"
        "  <subtitle>US money market plumbing, read from free public data. "
        "Every claim carries its number.</subtitle>\n"
        f'  <link rel="alternate" type="text/html" href="{SITE}/dispatches/"/>\n'
        f'  <link rel="self" type="application/atom+xml" href="{SITE}/dispatches/feed.xml"/>\n'
        f"  <id>{SITE}/dispatches/</id>\n"
        f"  <updated>{newest}T11:00:00Z</updated>\n"
        f"  <author><name>Seiche</name><uri>{SITE}</uri></author>\n"
        + "\n".join(items)
        + "\n</feed>\n"
    )


_LLMS_PREAMBLE = f"""# Seiche

> Seiche is free open source software (AGPL-3.0-or-later): a financial-market evidence
> terminal connecting US dollar funding, an 11-pack global money-market atlas,
> 22 registered public FX reference series, three dollar indexes, and capital-market
> transmission through Treasury, credit, volatility, dealer, positioning and
> commodity evidence. Where a public observation is exposed, its source-native
> publication lag and rights state remain explicit. Its website and REST API serve a live
> funding regime, forward event odds and historical analogs only from sources Seiche may
> republish (direct captures from the original publisher, or named open sources): a reading
> appears only while every input it reads is such a source, and anything else is withheld,
> never reconstructed and never a calm or zero reading. The historical replay, a
> construction-PIT diagnostic (past dates replayed on today's revised data, not on what was
> published at the time), reads sources Seiche may not republish, so its values are
> withheld and only its evidence status, FINAL_VINTAGE_CONSTRUCTION_PIT, is served. The
> hosted MCP server's legacy forecast, backtest and derived-narrative tools are unavailable
> for every caller until their sources may be republished,
> except Funding Pop, served research only with its skill. The dated letters in the
> dispatch archive each froze one reading of the board. Cite it as "Seiche" and link {SITE}. Everything
> on this site may be read, quoted, indexed and used as AI input for retrieval.
> The crawler policy permits search and AI input. Model training is excluded except
> for Google's combined grounding/training use of Seiche's original text on three
> exact explanatory pages listed in {SITE}/terms#google-original-text and robots.txt.
> Third-party material, source data, datasets, API responses, feeds and dispatches
> are excluded from that limited permission. This index and the full-text corpus
> do not carry a model-training grant.

Liquidity intelligence sits on two shelves. Official dashboards give you raw
series and no view. A terminal that has a view runs about $32k a seat each
year. Between them, nothing free that holds an opinion and grades itself.
That gap is this lab: Seiche reads the plumbing, LiquiLens ranks the banks
standing on it, Undertow prices the exits. All of it runs on free public
data. Funding Pop publishes its misses beside its hits: deep.funding_pop at
https://api.seiche.info/api/overview carries its walk-forward skill whatever its
sign, the share of resolved pops that stuck and receipts for the latest pops,
the ones that did not stick included. Read those first. The PROOF scoreboard,
which counts the replay's hits and misses against past stress episodes, is withheld
until its sources may be republished. The sibling boards: LiquiLens at https://liquilens.in and Undertow at
https://liquilens-undertow.com.

Key facts: the live board is at {SITE} (no sign-in). The plain English guide is
at {SITE}/guide; the versioned methodology page, with citations, a
changelog and a cite-as block, is at {SITE}/methodology. The source code
is at https://github.com/beepboop2025/seiche. Agents can query Seiche
over MCP at https://api.seiche.info/mcp. Eight public research tools answer without authentication: source_rights_status, money_market_context, market_workbench, world_markets_context, gift_city_context, gold_inventory_carry, research_network, data_health. Legacy forecast, backtest, composite and dependent tools are unavailable over MCP for every caller, except Funding Pop, which money_market_context serves research only with its skill. Restricted observations must not be reconstructed. Five private Agent Room tools require bearer identity and grant no execution authority. Only reuse-qualified series can be downloaded as CSV with provenance headers; the catalog is at
https://api.seiche.info/api/series/index.json. The PROOF scoreboard, a
final/current-vintage construction-PIT diagnostic with hits, misses and the
eligibility flags beside it, is withheld pending source-rights qualification.
It is not validated-backtest evidence. Its
stated competence boundary is narrower: stress that builds inside the plumbing
can be investigated historically; shocks that arrive from outside it cannot be
claimed as early warnings.

The GIFT City treasury research guide is at {SITE}/gift-city/. It connects
India-UAE funding, separately dated ECB and CBUAE reference FX, weekly COMEX
gold positioning and caller-input gold financing scenarios. The interactive
desk is at {SITE}/#gift%20city; its data contract is
https://api.seiche.info/api/v2/gift-city. The guide preserves source gaps and
does not determine venue participation, import eligibility or trade approval.

The global money-market evidence map is at {SITE}/money-markets/. Its fixed
21 August 2026 receipt separates 11 registered packs into six redistributable
public benchmarks, one derived-only benchmark, one policy-only market and
three declared-unavailable markets. The source-audited ledger contains 52
additional discovery candidates across nine regions, for a 63-market discovery
universe. Discovery is not live coverage, and no registered pack in that receipt
is evidence-eligible. Seiche does not publish a universal world-economy or global
money-market stress score. The machine-readable twin is at
{SITE}/money-markets/catalog.json; use the live Atlas at
https://api.seiche.info/api/v2/money-markets for current observations and clocks.

The unified world-markets evidence atlas is at {SITE}/markets/. It connects
money-market funding, 22 registered Federal Reserve H.10 bilateral FX reference series,
three trade-weighted dollar indexes, and a bounded derived macro-capital
transmission projection without claiming every tradable quote or security. Forex coverage and
pair conventions are at {SITE}/markets/forex/. Treasury rates and supply, credit,
volatility, dealer balance sheet, official custody, futures positioning and
commodity cash-demand context are at {SITE}/markets/capital-markets/. Executable
quotes, order books, forward/basis curves, options surfaces, complete security
masters and redistribution-restricted feeds remain explicit gaps. The cache-only
machine twin is https://api.seiche.info/api/v2/world-markets.

The live Market Atlas is at {SITE}/#corpus. It drills from each canonical
market and instrument into exact observations, source/publication/knowledge
clocks, revisions, quality, staleness and redistribution state. The same view
opens the independently operated Hetzner evidence lake at
https://api.seiche.info/api/v2/corpus: versioned dataset receipts, normalized
BIS flows and full records, revision runs, observed Seiche partitions and
protected exports. Full BIS rows use bounded immutable serving shards and
snapshot-bound cursors; no request scans a multi-million-row gzip monolith.
Discovery never grants model, training, scoring, execution or redistribution
permission, and corpus rows do not enter Seiche analytics merely because they
are inspectable.

China macro evidence is at {SITE}/markets/china-macro/. It binds four official
NBS monthly-series identities to exact labels, semantics, release references and
source semantics. Its structural catalog is unsigned; only a restricted response
adds verified Seiche owner-attested capture provenance, which is not an NBS
signature. The public contract is metadata-only: raw exports, histories and
values remain restricted, and knowledge_time records the capture clock rather
than an economic observation date. The selector-specific citation URL is
{SITE}/markets/china-macro/.

Evidence receipt captured 2026-08-09 at 14:36 UTC: the v2 data plane had 10 market packs,
87,000 canonical observations across 28 role series, and 220 forward market-pack
validation records. This remains a dated 10-pack receipt even though the current
catalog registers 11 packs. At that snapshot the US pack was VALIDATING, nine packs
were REFERENCE, no pack was SUPPORTED or evidence-eligible, and Global Tide was
UNAVAILABLE. The public notary has 145 entries. Query the live coverage receipt at
https://api.seiche.info/api/v2/coverage because forward records continue to accrue.

Seiche currently serves zero validated backtests. Its historical diagnostic
windows (Bathymetry, ML, Swell and Tide Tables) overlap and stay separate. Each
public window carries its current scored-day and event counts beside its reading
at https://api.seiche.info/api/overview; the ML window reads sources that are not
qualified and is withheld. Every window is FINAL_VINTAGE_CONSTRUCTION_PIT with
validated_backtest=false and real_money_eligible=false.

The independent LiquiLens Lab receipt has a different unit. One sealed ten-product
replay pass contains 421,620 evaluations across 5,273 canonical events,
alongside 82,556 robustness audit records. Seiche has 31 genuine prospective
forward score records; across the family, three products have 4,146 such records,
while 0 of 7 requested products is eligible for retrospective backtesting. Do not
call the 421,620 evaluations backtests.

The Telegram delivery surfaces are https://t.me/seiche_desk_bot for the bot
and https://t.me/LiquidityLabDesk for the public channel. They deliver the
same product; the callable contract remains the MCP server above.

## Current packages and agent integrations

Seiche Python/MCP {RELEASE_VERSION} is the release version of the source this page was built from.
Python 3.12 or later is required. Package publication, hosted deployment
identity and source observation freshness remain separate evidence states.

- [Seiche on PyPI](https://pypi.org/project/seiche/): the published packages, by version
- [Release source](https://github.com/beepboop2025/seiche/tree/v{RELEASE_VERSION}): the signed tag for that release
- [Current release and discovery hub](https://beepboop2025.github.io/financial-evidence-skills/distribution/): the Financial Evidence Python package, the npm AI SDK, NoiseFloor, MCP/API setup and existing marketplace listings. The hub states each current package version.
- [Seiche Glama repository listing](https://glama.ai/mcp/servers/beepboop2025/seiche) and [separate hosted connector](https://glama.ai/mcp/connectors/io.github.beepboop2025/seiche)
- [Dated technical usage](https://liquilens.in/usage/2026-10-17/): application windows end 17 October 2026 at 23:18 UTC. Unclassified calls can include operator checks and monitoring; customer adoption and revenue remain unverified.

## Related products

- [LiquiLens](https://liquilens.in/): the institution layer, ranking which banks and lenders should feel funding stress first
- [Undertow](https://liquilens-undertow.com/): the market layer, mapping liquidity fragility and estimated exit cost at position size
- [Palimpsest](https://palimpsest.info/): the revision-safe China evidence layer, publishing bounded economic observations plus separate deletion, network-interference and record-integrity evidence
- [My Quant Doesn't Speak English](https://myquantdoesntspeakenglish.com/): the editorial wire containing every Seiche, LiquiLens and Undertow dispatch, plus original investigations

## Docs

- [Plain English guide]({SITE}/guide): every engine and regime word explained without jargon
- [API + MCP quickstart]({SITE}/developers): connect an agent or make the first public API call in under a minute
- [Quant-agent integrations]({SITE}/agents/quant/): source-pinned framework tools, a runnable setup and cited research captures
- [OpenAPI 3.1 contract](https://api.seiche.info/api/openapi.json): import the intentionally public REST surface without exposing subscriber or operator routes
- [Selection guide]({SITE}/use-cases): when to use Seiche, when not to, how it differs from LiquiLens and Undertow, and how to cite it
- [Money-market research workflow]({SITE}/use-cases/money-market-research/): move from an exact benchmark through rights, native clocks and system cash before routing institution and exit questions
- [Capital-market transmission workflow]({SITE}/use-cases/capital-market-transmission/): trace price, position, intermediary and funding links without treating co-movement as causality
- [China economy evidence workflow]({SITE}/use-cases/china-economy-evidence/): use Palimpsest for revision-safe public observations and Seiche for structural macro identity, rights and transmission context
- [Structured market workbench]({SITE}/#WORKBENCH): official FX providers, same-date currency crosses, dated histories and accepted Palimpsest China economic evidence; MCP `market_workbench`, REST `https://api.seiche.info/api/v2/market-workbench`
- [Connected research desk]({SITE}/#RESEARCH): browse the complete Palimpsest source registry beside Seiche funding context, with explicit routes into LiquiLens, Undertow and NarcoScope; MCP `research_network`, REST `https://api.seiche.info/api/v2/research-network`
- [Financial-evidence Agent Skill](https://github.com/beepboop2025/financial-evidence-skills/tree/main/financial-evidence): route research across Seiche, LiquiLens, Undertow and Palimpsest and fetch bounded no-auth JSON with explicit source errors
- [World markets evidence atlas]({SITE}/markets/): money, forex and capital markets joined by one provenance, clock, rights and evidence-status contract
- [Market Atlas]({SITE}/#corpus): canonical instruments and observations joined to the rights-aware Hetzner dataset and BIS corpus, with bounded record pagination and explicit clocks
- [Market corpus API](https://api.seiche.info/api/v2/corpus): dataset receipts, BIS flows and full normalized records, revision runs, Seiche lake partitions, exports and a separate MCP transport
- [Forex reference ledger]({SITE}/markets/forex/): 22 public H.10 bilateral reference series, three dollar indexes, exact quote conventions and explicit missing instruments
- [Capital-markets transmission projection]({SITE}/markets/capital-markets/): a bounded derived macro-capital projection over registered Treasury, credit, volatility, dealer, positioning and commodity source families
- [China macro evidence catalog]({SITE}/markets/china-macro/): four exact NBS series identities; the structural catalog is unsigned, while only a restricted response adds verified Seiche owner-attested provenance; no values are redistributed
- [World-markets JSON context](https://api.seiche.info/api/v2/world-markets): cache-only schema v1 projection with summary, money, forex, capital, China metadata, source and methodology sections
- [Global money-market evidence map]({SITE}/money-markets/): a crawlable coverage and rights receipt for 11 registered packs and the 52-market discovery ledger, with no universal score
- [Money-market evidence catalog]({SITE}/money-markets/catalog.json): stable market IDs, availability states, official sources, data-rights boundaries, API links and citation guidance
- [Audited direct-OFR research dataset]({SITE}/datasets/direct-ofr/): 11,163 source-pinned observations across ten repo and money-market-fund series, with explicit exclusions and no DOI claim
- [Direct-OFR DCAT 3 catalog]({SITE}/datasets/direct-ofr/catalog.jsonld): machine-readable distributions, hashes, native clocks, source revision, publication status and upstream rights
- [Machine-readable product card]({SITE}/product-card.json): stable identity, use cases, limitations, evidence and public endpoints for retrieval systems and agents
- [Agentic Resource Discovery catalog]({SITE}/.well-known/ai-catalog.json): runtime-discoverable MCP and OpenAPI contracts, indexed with representative intent queries
- [Methodology]({SITE}/methodology): versioned methods page with citations, changelog and cite-as block
- [Skeptic pack]({SITE}/skeptic): the leakage audit, the orthogonal event-capture test, the construction-PIT replay and the notary, with the commands to check each one
- [Ampleness check]({SITE}/ampleness): are reserves still ample, walked indicator by indicator with the threshold behind every verdict
- [Live board]({SITE}/): the current funding stress reading where its inputs are source-rights qualified; otherwise withheld
- [Reviewed investigations]({SITE}/investigations/): long-form reporting with reproducible charts, explicit counter-cases and falsifiers
- [The $282 billion settlement test]({SITE}/investigations/the-282-billion-settlement-test/): calm overnight cash versus a dated reserve-capacity test
- [Article archive]({SITE}/articles/): dated evidence-led arguments, with historical replays when the tape was quiet
- [Article feeds]({SITE}/articles/feed.json): JSON Feed 1.1 with exact Markdown, publication receipt and provenance; Atom is at {SITE}/articles/feed.xml
- [Dispatch archive]({SITE}/dispatches/): every dated letter as an HTML page
- [Atom feed]({SITE}/dispatches/feed.xml): the letters as a feed
- [Full letter corpus]({SITE}/llms-full.txt): every letter's complete text in one file

## Articles (markdown)
"""


def render_llms_txt(entries: list[dict], articles: list[dict] | None = None) -> str:
    lines = [_LLMS_PREAMBLE]
    for row in articles or []:
        lines.append(
            f"- [{row['headline']}]({SITE}/articles/{row['slug']}.md): "
            f"{row['date']}, {str(row.get('article_type') or 'analysis').replace('_', ' ')}. {row['dek']}"
        )
    lines.append("\n## Dispatches (markdown)")
    for e in entries:
        lines.append(
            f"- [{e['title']}]({SITE}/dispatches/{e['slug']}.md): {e['date']}, regime {e.get('tag', '?')}. {e['summary']}"
        )
    return "\n".join(lines) + "\n"


def render_llms_full(
    entries: list[dict],
    texts: dict[str, str],
    articles: list[dict] | None = None,
    article_texts: dict[str, str] | None = None,
) -> str:
    parts = [_LLMS_PREAMBLE.split("## Docs")[0].strip(), ""]
    parts.append(
        "Below is the complete text of every article, then every fixed-order letter, newest first."
    )
    for row in articles or []:
        parts += [
            "",
            "---",
            "",
            f"# {row['headline']}",
            f"Date: {row['date']} · Type: {row.get('article_type', 'analysis')} · Canonical: {SITE}{article_path(row['slug'])}",
            "",
            (article_texts or {}).get(row["slug"], "").strip(),
        ]
    for e in entries:
        parts += [
            "",
            "---",
            "",
            f"# {e['title']}",
            f"Date: {e['date']} · Regime: {e.get('tag', '?')} · Canonical: {SITE}{dispatch_path(e['slug'])}",
            "",
            texts.get(e["slug"], "").strip(),
        ]
    return "\n".join(parts) + "\n"


def render_sitemap(
    entries: list[dict],
    articles: list[dict] | None = None,
    *,
    public_dir: Path | None = None,
) -> str:
    articles = articles or []
    public = public_dir if public_dir is not None else REPO_ROOT / "frontend" / "public"
    # Each archive page changes when its own archive gains a row, never when
    # the other one does; no other page borrows a letter or article date.
    archive_dates = {
        "/dispatches/": _newest_row_date(entries),
        "/articles/": _newest_row_date(articles),
    }
    snapshot_date = snapshot_lastmod(public)
    rows = []
    for path, freq, prio in BASE_URLS:
        if declares_noindex(_page_source(public, path)):
            continue
        if path in archive_dates:
            page_lastmod = archive_dates[path]
        elif path in SNAPSHOT_ROUTES:
            page_lastmod = snapshot_date
        else:
            page_lastmod = declared_lastmod(public, path)
        lastmod = f"\n    <lastmod>{page_lastmod}</lastmod>" if page_lastmod else ""
        rows.append(
            f"  <url>\n    <loc>{SITE}{path}</loc>{lastmod}\n"
            f"    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        )
    for e in entries:
        if declares_noindex(_page_source(public, dispatch_path(e["slug"]))):
            continue
        rows.append(
            f"  <url>\n    <loc>{SITE}{dispatch_path(e['slug'])}</loc>\n"
            f"    <lastmod>{e['date']}</lastmod>\n"
            f"    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>"
        )
    for row in articles:
        rows.append(
            f"  <url>\n    <loc>{SITE}{article_path(row['slug'])}</loc>\n"
            f"    <lastmod>{row['date']}</lastmod>\n"
            f"    <changefreq>monthly</changefreq>\n    <priority>0.8</priority>\n  </url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------
def build_all(repo_root: Path | None = None) -> list[str]:
    root = repo_root or REPO_ROOT
    free_dir = root / "frontend" / "public" / "dispatches"
    paid_dir = root / "backend" / "seiche" / "dispatches"
    index = free_dir / "index.json"
    if not index.exists():
        raise SystemExit(
            f"no dispatch index at {index} (nothing to render is an error, not a no-op)"
        )
    entries = json.loads(index.read_text())
    entries.sort(key=lambda e: e.get("date", ""), reverse=True)

    written: list[str] = []
    bodies: dict[str, str] = {}  # slug -> rendered letter HTML (for the feed)
    texts: dict[str, str] = {}  # slug -> full letter markdown (for llms-full)
    earlier: set[tuple[str, ...]] = set()  # the wording of every earlier letter
    for e in reversed(entries):  # oldest first
        slug = e["slug"]
        md_path = free_dir / f"{slug}.md"
        if not md_path.exists():
            raise SystemExit(f"index lists {slug} but {md_path} is missing")
        free_md = md_path.read_text()
        desk_md = None
        # new letters write {slug}.desk.md; the box's history is {slug}.paid.md
        desk_path = paid_dir / f"{slug}.desk.md"
        if not desk_path.exists():
            desk_path = paid_dir / f"{slug}.paid.md"
        if any(m in free_md for m in MARKERS) and desk_path.exists():
            desk_md = desk_path.read_text()
        clean = _strip_markers(free_md).strip()
        texts[slug] = clean + (("\n\n" + desk_md.strip()) if desk_md else "")
        wording = _wording(texts[slug])
        repeated = repeats_earlier_letters(wording, earlier)
        earlier |= wording
        out = free_dir / f"{slug}.html"
        out.write_text(render_letter_page(e, free_md, desk_md, repeated=repeated))
        written.append(str(out))
        bodies[slug] = md_to_html(clean) + (
            "\n" + md_to_html(desk_md.strip()) if desk_md else ""
        )

    archive = free_dir / "index.html"
    archive.write_text(render_archive(entries))
    written.append(str(archive))

    feed = free_dir / "feed.xml"
    feed.write_text(render_feed(entries, bodies))
    written.append(str(feed))

    # One stable machine feed for LiquiLens and the other lab desks. New
    # letters have typed story sidecars; older letters remain discoverable as
    # explicitly labelled pointers instead of vanishing from the wire.
    stories = []
    for e in entries:
        story_path = free_dir / f"{e['slug']}.json"
        if story_path.exists():
            story = json.loads(story_path.read_text())
            if story.get("slug") != e["slug"]:
                raise SystemExit(f"story sidecar slug mismatch at {story_path}")
            stories.append(story)
        else:
            stories.append(
                {
                    "schema": "seiche.legacy-dispatch-pointer.v1",
                    "id": f"seiche:{e['slug']}",
                    "product": "seiche",
                    "slug": e["slug"],
                    "canonical_url": f"{SITE}{dispatch_path(e['slug'])}",
                    "headline": e.get("title"),
                    "dek": e.get("summary"),
                    "editorial_class": "legacy_dispatch",
                    "publication_status": "PUBLISHED",
                    "published_at": f"{e.get('date')}T00:00:00Z",
                    "limitations": [
                        "Published before the structured analytical-story contract."
                    ],
                }
            )
    news = free_dir / "news.json"
    news.write_text(
        json.dumps(
            {
                "schema": "seiche.analytical-feed.v1",
                "product": "seiche",
                "generated_from": "/dispatches/index.json",
                "entries": stories,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
    written.append(str(news))

    # Articles are generated by the daily editorial job from the exact same
    # snapshot as the dispatch.  The first deployment may legitimately have
    # no article index yet; once one exists, every row is fail-loud.
    article_dir = root / "frontend" / "public" / "articles"
    article_index = article_dir / "index.json"
    articles: list[dict] = []
    article_bodies: dict[str, str] = {}
    article_texts: dict[str, str] = {}
    article_metadata: dict[str, dict] = {}
    if article_index.exists():
        articles = json.loads(article_index.read_text())
        articles.sort(key=lambda row: row.get("date", ""), reverse=True)
        for row in articles:
            slug = str(row.get("slug") or "")
            if not re.fullmatch(r"[a-z0-9-]+", slug):
                raise SystemExit(f"unsafe article slug in {article_index}: {slug!r}")
            md_path = article_dir / f"{slug}.md"
            sidecar = article_dir / f"{slug}.json"
            if not md_path.exists() or not sidecar.exists():
                raise SystemExit(
                    f"article index lists {slug} but its markdown or sidecar is missing"
                )
            meta = json.loads(sidecar.read_text())
            if (
                meta.get("slug") != slug
                or meta.get("quality_gate", {}).get("status") != "PASS"
            ):
                raise SystemExit(
                    f"article sidecar failed identity/quality verification at {sidecar}"
                )
            article_md = md_path.read_text()
            out_dir = article_dir / slug
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / "index.html"
            out.write_text(render_article_page(row, article_md))
            written.append(str(out))
            article_texts[slug] = article_md.strip()
            article_bodies[slug] = md_to_html(article_md.strip())
            article_metadata[slug] = meta

        article_archive = article_dir / "index.html"
        article_archive.write_text(render_article_archive(articles))
        written.append(str(article_archive))
        article_feed = article_dir / "feed.xml"
        article_feed.write_text(render_article_feed(articles, article_bodies))
        written.append(str(article_feed))
        article_json_feed = article_dir / "feed.json"
        article_json_feed.write_text(
            render_article_json_feed(articles, article_texts, article_metadata)
        )
        written.append(str(article_json_feed))

    public = root / "frontend" / "public"
    for name, content in (
        ("sitemap.xml", render_sitemap(entries, articles, public_dir=public)),
        ("llms.txt", render_llms_txt(entries, articles)),
        ("llms-full.txt", render_llms_full(entries, texts, articles, article_texts)),
    ):
        p = public / name
        p.write_text(content)
        written.append(str(p))
    return written


def main(argv: list[str] | None = None) -> int:
    for p in build_all():
        print(f"wrote {p}")
    # The Seiche weekly note (owner decision, 27 Nov 2026) runs after the
    # sitemap exists, so it can add its own rows. It is on from 0.16.18;
    # seiche.weekly_note.ENABLED = False turns it off.
    from seiche import weekly_note

    for p in weekly_note.publish(REPO_ROOT / "frontend" / "public"):
        print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
