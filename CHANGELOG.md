# Changelog

## 0.16.21: the state bond desk follows RBI, weekday freshness, a pending reuse basis (2026-12-15)

- The Indian state government securities desk follows RBI's releases instead of stopping at its packaged history. The source worker checks RBI's press release index every six hours (30 minutes after a failed check, which only logs a warning), admits a release only when every security reconciles with the release's printed notified and allotted totals, keeps earlier corrected receipts and publishes atomically under the runtime data directory. `/api/v2/india-sdl` merges those releases with the packaged history, which now runs to RBI's full result for 17 November 2026: 22 securities, a rejected bid keeps its missing cut-off yield, and Rajasthan's 2036, 2042 and 2052 securities stay separate. Each security carries the RBI release date, capture time and archived document digest (#464).
- A daily money-market source is aged in weekdays, Monday to Friday: fresh through 3 weekdays and aging through 5, so a Thursday print read on a Monday, the newest print that exists, is fresh. Mid-week the rule is the one it replaces, day for day, and a daily print 8 weekdays old still reads stale. Weekly and monthly sources keep their calendar thresholds, the age shown on a card stays in calendar days, and `freshness.thresholds_days` says what each cadence is counted in, on a served snapshot too (#485).
- The home page's connected upgrades block takes the revision liquilens.in serves (90f2e77c): the institution card follows each institution's latest filing instead of the retired review queue wording, and the Seiche card keeps the live release read from `/api/health` (#485).
- The source-rights output no longer quotes an informal owner line as the reuse basis for four sources. Each decision carries a neutral `reuse_basis`, pending a written licence or terms review, and `reuse_basis_status: pending_written_review`; no licence is claimed, and the registry fails closed on a decision without a known status. Statistics are labelled by the history actually on file: the 1-year z and the 3-year percentile are withheld below 28 elapsed days or the engine's minimum count, and are always served with `robust_z_window` and `percentile_window`. Short history reads as insufficient, never as a neutral reading. A static `/demo/` page shows one dated `source_rights_status` call, marked SAMPLE OUTPUT, NOT LIVE (#493).
- The crypto collector keeps the daily candle series it completed when a sibling stablecoin acquisition fails outside the typed source-fault handler, and reports that failure as one typed fault. On 20 November such a failure cost the public board three dated candle clocks (#462).
- A live board build reuses the last completed CAESar fit when every dated input is identical (each normalized daily value, observation timestamp and dtype), so an unchanged spread history is not refitted on every build. An incomplete fit, a nonfinite solver result or a refused quantile LP is never reused, and new or revised values take a cold fit. On 19 to 20 November, 83 board builds in 24 hours exceeded the 840-second budget, and worker stack samples found the board thread in these fits (#453).
- The GIFT City gold carry calculator starts empty: the synthetic example and its button are gone, every figure waits for the reader's own input, and the ACT/360 day count stays selected because it is a convention, not a figure (#494).
- The research network's NarcoScope step no longer names a Telegram bot that no longer resolves; every Telegram handoff names one of the four live desk bots (#495).
- The Telegram Lab card states Undertow's segment tiers when no exit band is served, reads PARTIAL as a withheld rating, not calm, and opens with one plain finding from Undertow's free board, read only for a market whose rating is published (#490).
- The agent network's edge Worker keeps the last good copy of four public data reads and serves it when the origin fails or answers 5xx, for at most 72 hours (`LAST_GOOD_MAX_AGE_SECONDS` `"259200"`, the cap the code enforces, as the owner approved on 25 November), marked stale in its headers. Only a plain `GET` without a query string or credentials is stored or served (#475).
- lenis 1.3.27 to 1.3.30 in the frontend (#483). Two test patterns CodeQL flagged after 0.16.20 are fixed: the Mini App page test matches script tags case-insensitively, and the bot's outage line test parses its links and requires exactly one, `https://liquilens.in/`.
- The catalog declares the corpus receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r60` for this release; r59 stays on the 0.16.20 release commit. The Market Atlas corpus entry stays at 1.0.1 under its signed tag `market-corpus-v1.0.1`, and corpus observations, counts, hashes and rights are unchanged.

## 0.16.20: release fixes, the Telegram Mini App page, compact data_health (2026-12-08)

- `data_health` returns a compact summary by default: the release version and snapshot clock, collection faults and their count, counts by staleness and availability for every source, the oldest and latest fetch clocks, every source that is not fresh (most severe first, with its clocks, state, reason and rights restriction) and the sources whose history export is withheld. The optional, bounded `detail` argument (`"summary"` or `"full"`) returns every provenance row only on request. On the live 164-row board the default reply falls from 465,285 to 56,185 bytes on the wire. `faults` keeps its meaning, collection failures, as REST `/api/health` serves it, and the reading now says an empty list is not freshness. The agent-network freshness probe asks for `detail: "full"` only when the server advertises it (#488).
- A Telegram Mini App page at `/tg/` for the Seiche bot's Open App and menu buttons: Funding Pop with its research-only label, data health and source clocks, and links into seiche.info, read from the snapshot the desk reads; a withheld, missing or unreadable reading says so. It is noindex and out of the sitemap. One `_headers` rule lets only `/tg/*` be framed, and only by Telegram's three web origins, with `https://telegram.org` added to its script sources; every other path keeps `X-Frame-Options: DENY` and `frame-ancestors 'none'`, and the release seal accepts exactly that rule. The bot's two outage lines point at https://liquilens.in/ instead of the demo host (#491).
- The release's Python artifact verifier compares `Requires-Dist` with the specifiers in the build backend's order, and publish-mcp selects the reviewed recovery verifier the way publish-pypi does. Both commits were owner-signed for the 0.16.19 recovery (`v0.16.19-workflow.1` and `v0.16.19-workflow.2`) (#489).
- The container installs OpenSSL 4.0.4 (`openssl-4.0-libcrypto` and `openssl-4.0-libssl`) in both image roots for CVE-2026-107494 and CVE-2026-124709, the findings that stopped the 0.16.19 container (#489).
- Read H.10 under the declarations the Board has published since 8 December 2026. That day's package declares every H.10 series `CURRENCY` `NA` and `UNIT` `Number`; until then each rate declared its ISO currency and `UNIT` `Currency`, and the three dollar indexes `UNIT` `Index:_1997_Jan_100`. Frequencies, `FX` codes, multipliers and values are unchanged. Both readers of the series, the `fed_h10` Market Atlas adapter and the H.10 original-publisher capture, fail closed on that package, as designed, and the board has shown a `fed_h10` `VALIDATION_ERROR` fault since 8 December. Both now pin the new declarations as published; the earlier ones, or any further change, fail closed. The indexes stay January 2006 = 100 per the Board's technical Q&A, and no value is rescaled. Row evidence carries the declarations, so Atlas routine runs restate the rows inside their 45-day window as new vintages with the same values, and an H.10 capture stored under the earlier contracts is withheld until a refresh, never relabelled.
- The catalog declares the corpus receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r59` for this release; r58 stays on the 0.16.19 release commit. The Market Atlas corpus entry stays at 1.0.1 under its signed tag `market-corpus-v1.0.1`, and corpus observations, counts, hashes and rights are unchanged.

## 0.16.19: one simple menu, MCP GET retry, cookieless usage counts (2026-11-30)

- One simple menu, shared with LiquiLens and Undertow: the mast (Seiche, the product switcher, API & MCP), at most six tabs (Overview, Money markets, Markets, India, Research, Company) and one sub-tab row for the current group, from one source (`frontend/public/research-ui/header.html`) on the static pages, the pages rendered at publish time and the desk. Each label opens one destination: the evidence map and the desk view that both said "Money markets" are now "Evidence map" and "Money-market desk", and "GIFT City" is now "GIFT City guide" and "GIFT City desk". The desk's All tools menu lists only the 17 views that no sub-tab opens. The article and letter archives take the family shell and drop the web fonts the family no longer loads (#480).
- The homepage shows one hero before and after the app loads, its links stay on seiche.info, and the llms preamble, which the no-JS page lifts word for word, says each term plainly where it first appears (#480).
- The use-cases page says LiquiLens handles institution-level research screens, not early warning, in the visible answer and in its FAQPage data (#479).
- The MCP GET channel sends an SSE `retry` field of five minutes, so stock clients stop reopening it every second. Status, content type and the comment line are unchanged (#481).
- Cookieless, personless usage counts on seiche.info (first-party `/seiche-web.js` through the same-origin `/e/` relay) and on the hosted MCP route (off without a project token and the `posthog` package; the MCP surface is the same either way), with the privacy page updated (#486).
- The catalog declares the corpus receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r58` for this release; r57 stays on the 0.16.18 release commit. The Market Atlas corpus entry stays at 1.0.1 under its signed tag `market-corpus-v1.0.1`, and corpus observations, counts, hashes and rights are unchanged.

## 0.16.18: sitemap and homepage indexing fixes, the Seiche weekly note (2026-11-27)

- The sitemap takes each page's date from the page itself: the homepage and the ampleness page from the sealed snapshot they render, each archive from its newest entry, and every other page from the `dateModified` (else `datePublished`) in its own JSON-LD. A page that states no date gets none, and the hand-typed date table is gone (#477).
- The sitemap lists only pages that allow indexing. Share-card views and the withheld referee notice declare noindex and leave it; a published referee returns by itself. The next published sitemap drops 48 URLs on purpose: the 47 `/views/` pages and `/referee`, which are still served (#477).
- The homepage links the published record (articles, dated letters, investigations and the market maps) with plain links built from the archive indexes (#477).
- The direct-OFR dataset page links its final privacy and terms URLs and declares the catalog record's dates (#477).
- A test fails on any internal link to a `.html` redirect in committed pages and frontend source. The one exception is the connected-upgrades block that liquilens-site generates into the homepage: its funding API card still links `/developers.html` until that generator is fixed (#477).
- Add the Seiche weekly note (owner decision of 27 Nov 2026): a facts-only page at `/weekly/YYYY-MM-DD/`, due each Monday at 12:00 UTC and covering the previous Monday to Friday by observation date, with an archive at `/weekly/`. It states only changed observations from the public money-market desk of the sealed snapshot, each with its dates; a restricted series is named and never given a value. No person reviews a note: it is published only when the rights, facts-only, dated-numbers, no-daily-promise, changed-facts and phrase-overlap gates all pass (at most 20% of 8-word phrases shared with any of the last four notes), and a refusal is logged with nothing substituted. The no-daily-letter rule of 0.16.15 is unchanged; the cadence guard now allows this one stated weekly cadence. The step runs inside the existing "Render dispatch pages" step and is on from 0.16.18 (`seiche.weekly_note.ENABLED = True`), as the owner decided on 27 Nov 2026 after a test run over 14 published snapshots; the homepage lists the notes once the archive holds one (`WEEKLY_LISTED = true`). The first note is the issue of Monday 30 November 2026 (`seiche.weekly_note.FIRST_ISSUE`), due from 12:00 UTC that day: an earlier build composes nothing and logs `before_first_issue`. The weekly pages are written at publish time, so the static-page identity test leaves them out, as it does articles and dispatches. The weekly note treats the archive it reads back from the site as untrusted: each issue must be the ISO date of a Monday, each published_at an ISO clock and each terms link http or https, and no page is written outside weekly/. A failed archive read is retried and then served by seiche.pages.dev, the same deployment; the build stops only when neither hostname serves a verified archive (#478).
- The catalog declares the corpus receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r57` for this release; r56 stays on the 0.16.17 release commit. The Market Atlas corpus entry stays at 1.0.1 under its signed tag `market-corpus-v1.0.1`, and corpus observations, counts, hashes and rights are unchanged.

## 0.16.17: G.17 industrial production in its 2022 base (2026-11-25)

- Read G.17 industrial production in its new base. The Board's annual revision of 24 November 2026 rebased the total index (`IP.B50001.S`) from 2017 = 100 to 2022 = 100 and revised its history, so the release package now declares `UNIT` `Index:_2022_100`. Both readers of the series, the `fed_g17` Market Atlas adapter and the `INDPRO` original-publisher capture, failed closed on the first fetch after the republication, as designed, and the board showed a `fed_g17` `VALIDATION_ERROR` fault. Both now pin `Index:_2022_100`; a package that still declares the 2017 base is a changed package and fails closed like any other changed declaration. The US-USD instrument reads "index, 2022 = 100" and the G.17 legal notice names both bases. The series resumes once this ships. The `INDPRO` capture is the whole series, so a refresh replaces every level at once, and a capture stored under the 2017 contract is withheld rather than relabelled. Atlas routine runs restate only the months inside their 400-day window as new vintages; the older history is restated when `fed_g17` is backfilled. A test now holds every Board release package pin and its original-publisher contract to the same declarations (#476).
- The catalog declares the corpus receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r56` for this release; r55 stays on the 0.16.16 release commit. The Market Atlas corpus entry stays at 1.0.1 under its signed tag `market-corpus-v1.0.1`, and corpus observations, counts, hashes and rights are unchanged.

## 0.16.16: DONIA stale not blocking, MCP metadata by role, honest llms.txt, Market Atlas 1.0.1 (2026-11-24)

- Show CBUAE DONIA as stale with a named reason, not as a source fault, while centralbank.ae refuses automated access (HTTP 403 or 429, including a Cloudflare challenge). The last good observation keeps its date; every other DONIA failure and every other source still fault (owner decision of 2 November). The System tab's source clock audit prints the reason under the source state (#472).
- Losing a commit race to another collector is no longer a source fault. The API's board build and the legacy source worker each run the source sweep as soon as they start, so both refresh any source whose cache is past its TTL. For the three collectors that commit through a capture manifest (CBUAE DONIA, ECB FX and CBUAE FX), the second to commit recorded `SeriesBatchConflictError`, which the board shows as INTERNAL_ERROR "collector failed" until the next board. The manifest check still keeps that capture from replacing the committed generation; the collector now serves the validated generation the other committed, without a fault. A conflict with no validated competing generation still faults (#472).
- A source group that fails outside its adapter's own fault path, and a failed DONIA, ECB FX or CBUAE FX refresh, write one private log line naming the exception type only, never its text, so the type behind an INTERNAL_ERROR fault can be read from the service log (#472).
- The agent gateway accepts the reviewed research-data 1.3.0 contract. `agents.seiche.info/v1/source-data` and its OpenAPI document answered 502 `upstream_contract` once the upstream document moved from 1.2.0 to 1.3.0, whose paths, parameters, bounds and responses are unchanged. Any other version, a missing `info.version`, a changed path set, a non-GET method or an advertised parameter the gateway does not forward still fails closed. The workspace page header says what the 1.3.0 public view shows: Seiche sources keep their links, while LiquiLens and Undertow name the publisher and round observation counts (#474).
- `llms.txt` and the no-JS home page state what the website and REST API serve: the legacy funding regime, forward event odds and historical analogs as a source-rights projection, the construction-PIT diagnostic withheld except its evidence status, and the legacy MCP tools unavailable except Funding Pop. Funding Pop's misses are pointed to where they are served, and the hand-typed diagnostic window counts are gone; each window's counts are read from `/api/overview` (#474).
- The API description, the masthead of the no-JS full-board page and the Telegram share text drop "early warning" for Seiche's honest promise: state estimation, evidence organization and hypothesis tracking (#474).
- MCP metadata reads cleanly to directory scanners. The instructions and tool descriptions describe sibling tools by role instead of naming them; the two longest descriptions fall under 1,000 characters, with their section guide moved into the parameter descriptions; the Agent Room and community MCP wording drops credential trigger words; titles drop en and em dashes. A hygiene test gates every listed surface. No tool, parameter or behaviour changed (#471).
- The Market Atlas corpus catalog entry moves to version 1.0.1. 0.16.15 took the em dash out of its title ("Seiche Market Atlas: structured evidence corpus") without a version change, so the entry no longer matched its signed tag `market-corpus-v1.0.0` and the publication gate refused the website. The AI catalog entry, the `/.well-known/mcp.json` corpus listing and the gate tests say 1.0.1, which a new signed tag `market-corpus-v1.0.1` binds. Corpus observations, counts, hashes and rights are unchanged.
- The catalog declares the corpus receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r55` for this release; r54 stays on the 0.16.15 release commit.

## 0.16.15: free access only, publish-time pages in the family shell, source-rights site copy (2026-11-23)

- Keep Seiche free. Remove the dormant paid MCP quota tiers (`pro`, `founder`, `enterprise`), `SUBSCRIBER_TIERS` and `MCP_UPGRADE_URL` from `seiche/config.py`; the `POST /api/provision` payment webhook, `seiche/provisioning.py` and the `seiche provision` command; and the tier and subscriber wording in the MCP usage report, the Account tab, the two sign-in 401 responses and the MCP and Hermes docs. Anonymous callers keep 200 tool calls per UTC day and the 60 per minute burst, and free signed-in accounts keep 5,000 calls a day. Stored tiers are read in place, so no token is revoked and no migration runs; the `provisions` table stays and nothing reads it (#444).
- Remove the dormant x402 pay-per-call hook: `seiche/x402.py`, its `/mcp` wiring (the 402 challenge, verify and settle, and the `tools/list` price annotation) and `X402_PRICES_USD`. The five formerly priced tools answer exactly as before: the removed branch ran only when an `SEICHE_X402_*` variable was set, and none was set in any deployment. `ops/Caddyfile` drops `/api/provision` from the MCP routes and the payment and webhook signature headers from its CORS lists, and the use-cases page says Seiche has no payment path. Undertow's own x402 service is unchanged (#445).
- The MCP `initialize` `serverInfo.title` and the `/.well-known/mcp.json` card titles are `Seiche: World-markets evidence terminal` and `Seiche Market Atlas: structured evidence corpus`, without the em dash, matching `CITATION.cff` and the registry card, with a guard test; `serverInfo.name` stays `seiche` (#447).
- The four pages rendered at publish time (methodology, skeptic, ampleness and referee) take the family shell from one module, `seiche/family_shell.py`, so the site publication passes the family interface test that stopped the 0.16.14 publication (#450). The Skeptic leakage audit table scrolls inside a labelled, keyboard-accessible area on phones (#465).
- The no-JS home page and `llms.txt` render the current package block from `assemble.VERSION`, link the PyPI project and the signed tag instead of a versioned PyPI link, and leave other products' versions to the distribution hub. The static pages describe the source-rights release: what is served, what is withheld and why (#451).
- The website batch: shipped frontend copy uses plain punctuation, with a guard (#443); the OpenBB and spreadsheet kit link reaches the rendered entry page (#318); the registry card title drops the em dash and gains the site icons (#446); the static pages gain the icon set, social cards, structured data, the operator line and a neutral share card (#448); and the entry page gains a facts row and a "New on Seiche" section built from the served release and recent changes, with no hand-typed figure (#466).
- Owner copy decisions for 0.16.15: `access.trade_safety_status` reads `served_as_source_rights_projection`, as the developers page does; the terms page makes its Time Machine sentence conditional; the Descent page says the hits-and-misses scoreboard is withheld pending source-rights qualification; the README marks the Stack's probabilities and the Book's P&L unavailable pending source qualification and lists Funding Pop as a separate research-only block (`deep.riptide` and `riptide_sticky` are unchanged).
- No daily letter runs. The letter archive and the article archive both end on 24 September 2026, so no page, feed, `llms.txt` line or agent delivery handoff promises a daily letter, an 11:30 UTC letter or a daily article. Both archives are described as dated archives, and guard tests hold the rule.
- The static page identity test escapes every regular expression metacharacter in its meta tag helper (CodeQL).

## 0.16.14: official rates desk, MCP evidence text, Funding Pop research only (2026-11-15)

- Add official rates research: ECB government spot curves, the €STR distribution and its compounded averages, and Bank of Canada CORRA with policy, bill and sovereign references. `GET /api/v2/rates` (the catalog), `/api/v2/rates/series/{instrument_id}`, `/api/v2/rates/curves` and `/api/v2/rates/curves/{curve_id}`, `/api/v2/rates/spreads` and `/api/v2/rates/spreads/{spread_id}`, and `/api/v2/rates/funding-conditions` serve stored observations, matched-date curves and spreads, percentiles in each series' own history and per-source records under the existing `/api/v2/*` allow-list. `money_market_context` gains the sections `rates_catalog`, `funding_conditions`, `curve`, `spread` and `rate_series`; `tools/list` stays at eight tools. Missing dates are never filled. Bank of Canada rows carry no publication receipt and no validated bank calendar, so their publication time stays empty and their freshness UNKNOWN, and a funding market whose legs are current or UNKNOWN reads `unknown`, never `stale`; policy band rows are published on change dates, and the 12 June 2020 CORRA methodology change is stated. The desk's response cache holds only validated, canonical views (the same market set in any order is one entry), purges expired entries on every insert and keeps at most 256 entries (#439).
- The landing page and Today open on dated funding observations instead of the frozen worked example. The funding desk adds historical curve comparisons, same-date spread histories over chosen date windows, keyboard and hover readouts with data tables, and a searchable source-clock audit across the board, the atlas and the rates catalog. Null Treasury observations stay gaps in the charts, the panels share one bounded atlas read, and the rates desk opens even when the wider funding board is unavailable (#441).
- Every MCP result with structured content gains one text block after the JSON block, presenting its readings the way the family evidence presentation contract (version 1.1) does on every surface, built only from the payload served and printing "Not stated" for a missing slot. `structuredContent` and the first text block stay byte-identical and `tools/list` is unchanged. The presenter is vendored byte for byte in `seiche/mcp_text/vendor/present.py` with a digest test, and an error while rendering the block never fails the call (#437).
- Show Funding Pop as research only on the MCP and in alerts (owner ruling, 12 November). `money_market_context` (sections `summary` and `all`) returns its own `funding_pop` block: `claim_status` `research_only`, `validated_backtest` and `real_money_eligible` as the block has them, a label built from the block's own walk-forward validation, and `reading` equal to the `deep.funding_pop` block `/api/overview` publishes after the source-rights projection, or its withheld stub. It is never blended into the desk's rows, regime or summary. The `riptide_sticky` alert carries the same label; the alert code, the REST `deep.riptide` alias and the retired legacy tools are unchanged. The server instructions, the tool descriptions, `server.json`, the AI catalog and the developer, support and account copy name Funding Pop as the one exception.
- The Telegram desk bot keeps polling through a failed state write: each state file goes to a unique temporary file that is fsynced and renamed over the target, a failed write removes its temporary file, and a failed offset save is logged and retried on the next cycle instead of ending the poll loop (the 31 October ENOSPC crash loop). Shipped bot strings carry no em or en dashes, with a test. The bot ships through the fleet-bots sync, not this runtime release (#412).
- `publish-mcp.yml` retries a timed-out MCP Registry receipt GET within a 120 second budget and the existing 24 attempts; the publish step itself is never retried (#285).
- The `/markets/` atlas JSON-LD makes its four catalog Dataset entries self-contained, with the names, descriptions and creators of their canonical leaf pages and `sameAs` links, and gives the unified Dataset its own description, so search parsers read five complete Dataset items (#307).
- Dependencies: lenis 1.3.27 in the frontend (#374); opentelemetry-api 1.45.2 in `services/agent-activity` (#438); and the package build backend pins hatchling 1.33.0, pluggy 1.7.0, tomlkit 0.15.2 and trove-classifiers 2026.9.21.13, with the reproducibility contract test, the wheel `Generator` the artifact verifier requires and the sdist smoke installs moved in the same commit (#373).

## 0.16.13: India SDL auctions desk, one board-build thread, honest MCP copy (2026-11-12)

- Add the India state government securities (SDL) auctions desk. `seiche/india_sdl.py` reads a committed pack of every RBI "State Government Securities: Full Auction Result" press release from 8 April 2021 to 9 November 2026 (293 releases, 4,556 securities, 31 states and union territories). `money_market_context` gains `section='india_states'` (the latest auction day, a 52-week state table, a weekly series and one state's securities with their RBI release links), and `GET /api/v2/india-sdl` (`?state=`, `?history=true`) serves the same desk under the existing `/api/v2/*` allow-list. A cut-off printed as "-" or 0 stays empty, never a yield. Descriptive only: no spread to central government bonds, no forecast, no score; RBI attributed (#433).
- Ship that pack, `seiche/india_sdl_auctions.json`, in the wheel and the sdist as reviewed package data: the artifact verifier admits it by exact path. It was built offline by `backend/scripts/build_india_sdl.py` and is not rebuilt at release.
- Run every blocking stage of a board rebuild on one long-lived dedicated thread (`_BUILD_EXECUTOR`) instead of the event loop's shared default executor. Successive rebuilds had rotated through every worker, and each worker kept its own glibc arena (and, for the deep layer, its own OpenMP team), so the API process grew with every rebuild until it restarted. Sources, engines, payload, clocks and rights checks are unchanged, and Time Machine replays keep `asyncio.to_thread` (#434).
- `money_market_context` no longer points agents at `funding_stress_now`, which this release does not serve, and the daily MCP quota message now says the free allowance resets at 00:00 UTC, that Seiche has no paid tier and that voluntary support does not change limits (#432).
- The `ops/Caddyfile` comments say what each route serves without naming internal collectors, relay paths or cadence. No directive changed (#430).
- Every desk tab and every static page moves onto the family research interface that liquilens.in and Undertow use: the family header and tab row, one accent for every product, and the family tokens and stylesheets, vendored byte for byte. `scripts/research_shell.py` applies the family header to the 21 committed static pages. Presentation only: no data, route, request or copy of record changes (#435).

## 0.16.12: original-publisher sources and the per-engine projection (2026-11-09)

- Write only changed observations during series refreshes: `INSERT ... ON CONFLICT (mnemonic, obs_date) DO UPDATE ... WHERE value IS NOT excluded.value` replaces `INSERT OR REPLACE`, conversion happens before the writer lock, and each write logs its timings without series identities or values (#426).
- Read the Board's PRATES, H.4.1, H.15, H.10 and G.17 release packages through one pinned, bounded adapter (`seiche.sources.frb_release_package`); `fed_h41` and `fed_prates` now use it and keep every stored row's revision identity.
- Serve seven more H.4.1 lines (Treasury General Account and currency in circulation week averages; primary credit, liquidity swaps, foreign official reverse repos and repos, and custody holdings of Treasuries), IOER beside IORB (2008-10-09 to 2021-07-28), the H.15 3-month, 2-year, 10-year and 30-year constant maturities and 4-week and 3-month bill rates, 22 H.10 exchange rates and the three nominal dollar indexes, and G.17 industrial production, each cited to the Board on every served value; the FRED copies stay withheld.
- New roles keep these series out of every capability, the v1 composite and every engine; they appear on the money-market atlas and the US-USD series page only.
- Serve the FOMC federal funds target range from the NY Fed's EFFR rows and the Standing Repo Facility rate from its overnight repo results, as context that never becomes the policy anchor; the FRED DFEDTARU copy stays withheld.
- Serve U.S. nominal GDP (`US.BEA.GDP_NOMINAL_SAAR`, BEA `A191RC`) from BEA's own NIPA flat file with its series-register declaration pinned, cited to BEA; the FRED `GDP` copy stays withheld.
- Serve Eurosystem total assets (`EA.ECB.EUROSYSTEM_TOTAL_ASSETS`) from the ECB Data API beside the existing direct deposit facility rate; the FRED `ECBASSETSW` copy stays withheld.
- Read 56 of the 76 FRED series Seiche used from their original publishers: the Board's H.4.1, H.15, H.10, G.17, commercial paper and PRATES release XML zips (never the retiring Data Download Program), the NY Fed Markets API (SOFR, EFFR, the target range that replaces DFEDTARU, and ON RRP), BEA, BLS, the ECB, the Bank of England and the Bank of Japan.
- Record the owner's four 2026-11-08 source-use decisions (Fed CP with DTCC origin, the BLS API Terms of Service, Bank of Japan total assets on the free site, raw SONIA under the Bank of England's open licence) in `backend/seiche/source_decisions.json` and `docs/rights/`; the adapters and the public projection read them.
- Replace the all-or-nothing legacy gate with policy `seiche.public-source-rights.2026-11-09`: an engine, deep block, card or headline value is public only when every input it reads is an allowed direct or open source proven by the snapshot's provenance. The composite, the money desk, the funding-spread engines and the history family return; readings that depend on a FRED copy, the 17 blocked series or an unqualified source stay withheld.
- Publish the whole USD money desk (regime, narratives, diagnostics and charts) only when its own leg ids and the snapshot's provenance both prove every input, on the board, `/api/money-markets`, the `money_market_context` tool and the world markets context; otherwise the desk is projected card by card.
- Serve raw SONIA in the atlas with its Open Government Licence attribution and the Bank's Database clock.
- Show the NY Fed's own SOFR and the Board's PRATES IORB on the GIFT City USD funding row instead of an unavailable benchmark.
- Serve ON RRP take-up (`US.NYFED.ON_RRP_TAKEUP`) from the NY Fed's reverse repo results under the existing NY Fed Markets API record.
- Serve reserve balances (`US.FED.RESERVE_BALANCES_DIRECT`) from the Board's own H.4.1 release, public domain with the Board cited as the source on every served value; the FRED copy stays withheld.
- Serve Federal Reserve total assets (`US.FED.TOTAL_ASSETS_DIRECT`, H.4.1 `RESPPMA_N.WW`) from the same Board package and rights record, cited to the Board; the FRED `WALCL` copy stays withheld.
- Serve Treasury's own Daily Treasury Par Yield Curve Rates at 1M, 3M, 6M, 1Y, 2Y, 5Y, 10Y and 30Y (`US.TREASURY.PAR_YIELD_*`), a US Government work cited to Treasury on every served value; the FRED `DGS` copies stay withheld.
- Withhold the v2 US-USD reading: `/api/v2/markets/US-USD/gauge`, `/overview` and `/asof/{timestamp}` return the `seiche.source-rights-restriction.v1` refusal (403) because the legacy parity bridge copies the withheld v1 board; materializers compute the snapshot visibility stamp from their actual inputs; the markets catalog, coverage and series pages are unchanged. A sweep test calls every GET route and MCP tool against seeded restricted values.
- Serve the Board's commercial paper rates in the atlas (`US.FED.CP_AA_NONFINANCIAL_90D_DIRECT`, `US.FED.CP_AA_FINANCIAL_90D_DIRECT`) from the CP release, cited with their DTCC derivation, by the owner's 2026-11-08 decision; the H.15 copy stays off so each rate has one source.
- Serve BLS core and energy CPI in the atlas (`US.BLS.CPI_CORE_SA`, `US.BLS.CPI_ENERGY_SA`, role `CONSUMER_PRICE_INDEX`) through the keyless BLS API, by the owner's 2026-11-08 acceptance of its Terms of Service, with the statement those terms require.

## 0.16.11: static source-rights projection and source clocks (2026-11-01)

- Publish `/data/overview.json`, `/data/public.json` and `/data/book_history.json` with the same source-rights restriction as their API routes; the full board is written only to an explicit private build path outside the public web roots.
- Render the withheld state explicitly on the prerendered home page, the board, series and tab link cards and the Book; the website shows the funding board as withheld and keeps no earlier values on screen.
- Read RBI's renumbered outstanding repo and reverse repo rows, and carry the press RSS clock on full auction results.
- Age suppressed Federal Reserve commercial paper tenors under `fed-cp-intermittent-v1` instead of reporting them dead.
- Probe a released route, `/api/health`, in the daily security header check.
- Move the native recovery schedule to 18:31 UTC with its attestation tail at 20:46 UTC; a delayed tail before 12:00 UTC attests the previous UTC day's fresh, unattested execution index.

## 0.16.10 — source-rights release scope (2026-10-28)

- Expose eight verified research tool contracts and explicit source-rights status.
- Withhold legacy forecasts, backtests and unverified derived values for all callers.
- Use direct NY Fed / Federal Reserve IORB sources and ECB reference FX where permitted.
- Preserve source lineage, clocks, restrictions and authority validation.
- Bound cold-recovery allocator arenas so concurrent numerical work retains address-space headroom inside the existing sandbox limits.


<!-- markdownlint-disable MD024 -- Changelog sections intentionally repeat. -->

All notable changes to Seiche are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and releases follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Generated dispatches and routine market-data refreshes are not listed unless
they change a public contract, methodology, or release artifact.

## [Unreleased]

### 0.16.9 collector isolation and working System panels

- Keep late snapshot history reads and PIT writes off the API event loop, so
  storage contention does not block completed-board health responses.
- Isolate FRED and OFR cache and adapter failures per series. Keep successful
  peers and retain cached observation and retrieval dates unchanged.
- Record failed OFR refreshes even when cached observations remain available.
- Include editorial weights and regime thresholds in the completed board.
- Record public alert history automatically without sending notifications or
  consuming subscriber notification deduplication.
- Render explicit missing-data states, per-series failures, availability and
  fetch-only table clocks in the System tab; remove the permanent loading state.

### 0.16.8 container security and recovery reliability

- Install the signed Brotli library backports in both roots of the distributed
  container and verify the exact package and SBOM changes.
- Give native market CI a bounded 30-minute test window, retain complete logs,
  and propagate pipeline failures.
- Include deployment helpers in native recovery source verification so the
  controller and protected attestation tail verify the same input set.
- Warm the active SQLite database cache before startup audits when measured
  memory headroom permits; retain the full integrity and freshness checks.
- Update the hash-locked image renderer and frontend tooling, and enforce
  patched certificate-store and OpenBB HTTP client dependencies.
- Prepare OpenBB provider 0.1.2 to distribute the patched dependency floors.
- Prepare package version 0.16.8 and a new immutable corpus receipt, r42.
  Existing corpus bytes and evidence clocks remain unchanged; preparation
  does not establish deployment, recovery or publication acceptance.

### 0.16.7 publication reliability

- Declare the pinned workflow parser in the backend development dependencies so
  a clean FULL publisher can collect its release tests.
- Accept the established owner signing identities in package and MCP publication,
  and retain signed workflow recovery for container publication.
- Keep publication, backup, source health and recurrence acceptance separate.

### 0.16.6 upstream access and refresh diagnostics

- Stop FRED retries for authentication, access and legal restrictions; honor safe
  rate-limit delays within a bounded retry budget and keep source payloads private.
- Preserve cached observation clocks while exposing the failed refresh explicitly.
- Preserve upstream HTTP 401, 403, 429 and 451 through the agent gateway with
  sanitized reasons, human next steps and safe rate-limit timing. A 403 reports
  access denied; it does not assert a legal prohibition or authorize a fallback.
- Keep provider permissions, caller-token isolation and source rights unchanged.
  Deployment, recovery, package and publication acceptance remain separate gates.

### 0.16.5 bounded agent context and diagnostics

- Add optional compact India funding context and exact metric retrieval to the
  existing MCP tool while preserving complete legacy responses, evidence clocks,
  source permissions and unavailable states.
- Preserve authenticated operator attribution when Undertow appends fixed outcome
  reasons; retain raw totals and keep unclassified events separate.
- Synchronize the gateway's cryptography 50 dependency across its manifest and
  hashed runtime/test locks, with checks that catch mismatched exports.
- Document optional recurring-review evaluation using existing agent connections.
- Keep the static and interactive funding-question copy consistent with the
  existing prerender contract. Deployment, recovery and publication are separate
  acceptance steps; this candidate does not establish independent adoption.

### 0.16.4 evidence dates and editorial clarity

- Distinguish scheduled Treasury events from observations and lead funding
  articles with the argument, evidence and strongest counter-case.
- Derive series freshness and observation counts from non-missing values;
  preserve retrieval clocks, historical rows and valid zero observations.
- Describe the latest article by its actual publication date rather than
  implying that every retrieved edition was published today.
- Prepare a new package version and immutable corpus publication receipt.
  Deployment, recovery acceptance and publication remain separate gates.

### 0.16.3 daily source checks

- Check the six BIS quarterly series and four OFR monthly money-market-fund
  series every day. Their actual observation dates, publication frequency and
  freshness limits remain unchanged.
- Source-fetch cadence changes require the ordinary signed application and
  recovery acceptance before production activation.

### 0.16.2 release candidate

- Limit Google-Extended grounding/training permission to the three reviewed original
  product explanations while keeping source data and archives excluded.
- Publish three dated dollar-funding answers and show the verified Riptide paper
  allocation alongside Seiche's own funding evidence.
- Retain the accepted country desks, DONIA collection and recovery identity fixes
  from 0.16.1. Deployment and publication require new signed acceptance receipts.

### 0.16.1

- Connect official CBUAE DONIA observations to the AED card and preserve source clocks.
- Repair bounded country-atlas loading and separate recovery runtime/controller identities.
- Retain signed package/publication and ordinary recovery receipts; schedule restoration
  and genuine native recurrence require their separate acceptance evidence.

### 0.16.0 release candidate

- Add 34 country funding profiles using official public MOF, BoE, ECB, BIS,
  OECD/FRED and CBC observations; preserve daily, monthly and policy-decision dates.
- Expose dated policy, funding, liquidity and sovereign references through Money
  Markets, `/api/v2/country-funding/{country}` and the existing money-market MCP tool.
- Keep euro-area funding shared and national sovereign yields separate; missing
  maturities, restricted benchmarks and unreviewed calendars remain explicit.
- Seal reference-only market snapshots without inventing a calibrated gauge.
  Apply matching date windows and revision/rights selection across public views.
- Prepare corpus receipt `r30` without moving `r29` or changing corpus data/version.
  Deployment, recovery and publication require their original acceptance gates.

### 0.15.0 release candidate

- Add eight RBI collectors for policy rates, liquidity operations, daily money
  markets, primary T-bills, weekly OMO, fortnightly CD/CP aggregates, daily named
  government-bond benchmarks, monthly curves and dated auction references.
- Expose the India funding and sovereign curve desk through Money Markets,
  `/api/v2/india-funding` and `money_market_context(section="india")`.
- Calculate 2s5s, 2s10s, 5s10s and 10s30s with aligned dates and security identities;
  classify bull/bear flattening or steepening only when comparable observations exist.
- Preserve daily, monthly and auction definitions, source dates, provenance,
  rights and explicit gaps. Liquidity mechanisms remain supported interpretations,
  and India remains reference context rather than a validated historical pack.
- Prepare corpus receipt `r29` for the application successor without changing
  the independent corpus or OpenBB release identities.

### 0.14.1 release candidate

- Admit the exact gold inventory carrying-cost POST route through the gateway,
  preserving the bounded request body, trusted origin headers and adjacent routes.
- Tolerate vanished SSH-probe paths during recovery cleanup;
  permission and other unexpected inspection errors still fail closed.
- Preserve safe ECB timeout, HTTP and validation categories through isolated
  collector and public error boundaries without exposing exception details.
- Prepare corpus receipt `r28` for this new application source. Corpus data,
  OpenBB artifacts and prior release receipts retain their original identities.
- Validate the direct-OFR dataset against its retained metadata publication,
  independently of later software version changes.
- Keep deployment, four-lane source qualification and publication acceptance
  pending; local checks and prepared metadata do not establish a release.

### 0.14.0 release candidate

- Add a GIFT City treasury desk with INR/USD funding, source-separated CBUAE
  VAT-purpose and ECB reference FX, and dated COMEX gold CFTC positioning.
- Add exact-decimal gold inventory carrying-cost scenarios, JSON evidence exports,
  REST routes and the public `gift_city_context` / `gold_inventory_carry` MCP tools.
- Poll RBI hourly while preserving daily observations; apply its previous-business-day
  reporting convention and distinguish fresh, one-release aging and stale daily evidence.
- Admit only the reviewed CBUAE dataset with attribution, source-clock checks, atomic
  raw capture and provenance. AED DONIA and executable bullion quotes remain explicit gaps.
- Bind candidate publication metadata to new corpus receipt `r27`; corpus identity,
  data hashes and original evidence clocks remain unchanged.

## [0.13.16] - 2026-10-02

### Fixed

- Refresh weekly Federal Reserve H.4.1 inputs when the scheduled release crosses
  a cached fetch, instead of retaining the previous observation for twelve hours.
  Retry a delayed FRED mirror hourly while preserving source and fetch clocks.
- Evaluate H.4.1 freshness against Thursday publication, including federal
  holidays and New York daylight saving time, across short and long history aliases.
- Describe H.10 FX exports as daily observations released weekly, consistently
  with the existing source freshness policy.

### Changed

- Bind this application source to corpus receipt `r26`; independent corpus data,
  versions, rights and original evidence clocks remain unchanged.

## [0.13.15] - 2026-10-01

### Fixed

- Exclude the officially discontinued TED spread from the current Trade Safety
  evidence clock after 31 January 2022. Keep its history, original dates and
  staleness counts, and disclose that it has no direct replacement.
- Require the exact FRED TEDRATE identity and reject observations dated after
  its final published observation on 21 January 2022.

### Changed

- Bind this application source to corpus receipt `r25`; corpus data, independent
  versions, rights and original evidence clocks remain unchanged.

## [0.13.14] - 2026-10-01

### Fixed

- Exclude the officially retired IOER series from current evidence-age clocks
  after validating its identity and historical dates; retain its provenance.
- Label the daily Treasury General Account series as the opening balance
  across the money-market API, website, replay and social cards. Reject closing
  rows from the opening series even when they appear in a cached response.

### Added

- Cited agent and quant integration guides with native framework examples and
  explicit source, freshness and research limits.

### Changed

- Bind this application source to corpus receipt `r24`; the corpus version,
  data, source clocks and rights remain unchanged.

## [0.13.13] - 2026-09-30

### Fixed

- Bound private backup-inspection cache use while preserving complete archive,
  database, receipt, and availability validation.
- Require patched PyJWT in optional OpenBB provider 0.1.1.

### Changed

- Bind the new application source to corpus receipt `r23`; the independently
  versioned corpus and its original evidence clocks are unchanged.

## [0.13.12] - 2026-09-30

### Fixed

- Deliver current public institutional-flow readings across the Hetzner/Railway
  boundary without exposing the private Wake engine pack.
- Include per-section source dates and freshness; omit stale or unavailable
  readings and reject malformed, future-dated or oversized projections.
- Publish the allowlisted projection atomically after successful Wake runs.

## [0.13.11] - 2026-09-29

### Fixed

- Refresh legacy FRED SOFR, EFFR, IORB and overnight reverse-repo caches hourly
  so newly published observations reach the daily funding review promptly.
- Refresh the New York Fed secured-rate and standing-repo caches hourly,
  retaining daily observation cadence, original capture clocks and vintage
  history. Failed refreshes keep stale inputs visibly stale.

### Changed

- Bind the application version with corpus receipt `r21`; existing corpus data,
  source clocks and rights retain their original evidence boundaries.

## [0.13.10] - 2026-09-29

### Fixed

- Poll US funding sources hourly while retaining their native daily observation
  cadence, and bound inherited daily deadlines without bypassing circuit holds.
- Preserve canonical business-date labels when evaluating publication clocks;
  US daily observations with missed releases can no longer report fresh.
- Evaluate TGA against Treasury's next-business-day 16:00 New York deadline,
  including federal holidays and daylight saving time, at build and read time.
  Scheduled deadlines remain separate from unknown actual publication times.
- Refresh the legacy TGA cache hourly so the desk can collect newly released
  statements without waiting for the auctions cache's six-hour interval.
- Align backend bot regressions with the merged research menu and community
  links while retaining the single daily channel-post constraint.
- Close failed MCP meter connections and return explicit unavailable errors
  during SQLite contention without running unmetered tools or repeating the
  storage timeout for every message in a batch.
- Exclude live SQLite databases and sidecars from the recovery tree copy;
  create database snapshots only through the online backup API, close all
  handles explicitly, and give waiting writers a longer yield between steps.
- Poll the sparse daily OFR GCF rate and volume feeds hourly so a new actual
  print can replace older context promptly; no-print dates remain missing.
- Require signed installation and attestation-policy data for the actual native
  recovery deployment before it can lock, sign or export; missing admission
  waits within a fixed bound and invalid admission fails closed.

### Changed

- Bind the application version with corpus receipt `r20`; existing corpus data,
  source clocks, and rights retain their original evidence boundaries.

## [0.13.9] - 2026-09-27

### Added

- Ten homepage funding analytics views built from 18 eligible source histories,
  including overnight rates, exact-date spreads, balance-sheet series, commercial
  paper premiums, a common-date Treasury curve, SOFR changes and repo allocation.
- Keyboard chart inspection, expandable views, source tables and CSV/SVG export.
  Missing observations remain unavailable and source dates and units stay visible.

### Fixed

- Include the reviewed Caddy route-order correction that preserves Undertow
  service routes when Seiche's proxy configuration is sorted.

### Changed

- Bind the new application version with corpus receipt `r19`. Existing corpus
  data, rights and source clocks are unchanged; prior signed tags remain immutable.
  Runtime, package, registry and homepage publication require fresh release proof.

## [0.13.8] - 2026-09-25

### Fixed

- Accept a signed stopped-source proof for Railway instances marked `REMOVED`,
  allowing a new application transition after a workspace spending-limit shutdown.
  Scope, signature, unique instance identities and current-data checks still apply.

## [0.13.7] - 2026-09-25

### Added

- A shared dark research workspace with connected product navigation,
  source-dated economic charts, keyboard inspection and pausable motion.
- Typed, bundled chart and flow components, with validation of source dates,
  units, numeric observations and redistribution eligibility.

### Fixed

- Retain the last verified funding board during temporary API failures and
  recover through bounded requests and visibility-aware refreshes.
- Check publication credentials before expensive collection and build work.

### Changed

- Bind this application source with corpus receipt `r18`, preserving existing
  corpus data, source clocks, rights and immutable older release artifacts.
- Support separately built, signed frontend publication while preserving the
  original engine's generated evidence and validating the complete source history.

## [0.13.6] - 2026-09-24

### Fixed

- Align publication tests with the current product navigation and fallback shell.
  Require generated board and dispatch evidence inside `noscript`, preserve the
  existing shell bytes and keep source-owned social metadata unchanged.
- Scope simulated storage and heartbeat errors to their probe calls so memory
  profiler cleanup can perform its own filesystem operations normally. Production
  no-fallback, error-reporting and write/fsync/close assertions remain enforced.

### Changed

- Prepare a new signed software baseline for the corrected publication suite.
  Corpus receipt `r17` binds this application source without changing the corpus
  version, data, rights or source clocks. Existing 0.13.5 artifacts remain intact;
  activation and publication require fresh recovery and exact-source proof.

## [0.13.5] - 2026-09-24

### Fixed

- Bound the HiGHS solver to one native thread per persistent API worker. Repeated
  quantile fits retain their constraints, results, warnings and failure behavior
  without accumulating a separate default solver pool for every worker thread.

### Changed

- Prepare a new immutable software release for the solver correction while
  retaining the published 0.13.4 artifacts. Corpus receipt `r16` binds the new
  application source without changing the independently versioned dataset or
  its source clocks. Deployment requires fresh recovery and exact-source proof.

## [0.13.4] - 2026-09-15

### Fixed

- Run blocking source-cache operations in a bounded worker pool so they cannot
  stall the API request loop or occupy its health-check workers.
- Keep the last complete snapshot available while replacement evidence is
  saved, then publish the snapshot and readiness evidence together.
- Verify refreshed BIS data against its current materialization proof while
  retaining the immutable signed release baseline and rejecting count regressions.

## [0.13.3] - 2026-09-14

### Fixed

- Batch the coverage endpoint's sealed snapshots, collector states and historical
  record counts. PostgreSQL uses four read connections instead of one set per
  market; source clocks, private snapshot suppression, per-market faults and
  records outside the current market registry retain their existing meanings.
- Evaluate the explicitly identified FRED H.10 daily FX and dollar-index series
  against their weekly publication schedule, including Monday federal holidays.
  Preserve observation/fetch dates and daily frequency; expose scheduled release
  metadata separately from actual publication evidence. Cached trade-safety
  context reevaluates this policy without granting execution authority.

### Changed

- Prepare software, package and discovery metadata for `0.13.3`. The independent
  corpus receipt and direct-OFR observations, source identities and clocks stay
  unchanged. Dataset documentation follows the software tag. Activation and
  publication require fresh exact-source recovery and distribution proof.

## [0.13.2] - 2026-09-13

### Fixed

- Avoid repeated source-rights classification during a single snapshot scan.
  The bounded cache retains full traversal and checks current export permission
  for every request.
- Describe a level anomaly as a level when its observed change rounds to zero.
  Preserve Sonar's observed `last` values in analytical stories while retaining
  explicit zero values and each observation's date.
- Preserve the recovery probe's total deadline while allowing healthy responses
  that take more than five seconds after a bounded connection attempt.

### Changed

- Align software, package and discovery metadata with `0.13.2`. Corpus receipt
  `r13` records the same evidence generation; dataset values, hashes and original
  source clocks remain unchanged. Activation and publication require fresh
  exact-source recovery and distribution proof.

## [0.13.1] - 2026-09-09

### Added

- Add a bounded NY Fed historical importer that verifies the retained archive,
  reparses native annual responses, appends missing observations and resumes
  without replacing existing live vintages or duplicating completed imports.

### Fixed

- Preserve unknown source publication clocks in canonical observations and
  migrate existing SQLite and PostgreSQL stores without changing existing rows,
  evidence hashes or indexes. Use consistent ordering for nullable clocks.
- Keep actual ingestion times on archived data, native missing percentiles and
  the modern EFFR methodology cutoff. History does not become fresh or available
  in past knowledge cutoffs; forecast packs still require known publication times.

### Changed

- Align distribution metadata with `0.13.1` and corpus publication receipt `r11`.
  Existing corpus and direct-OFR dataset identities and content hashes are unchanged.

## [0.13.0] - 2026-09-09

### Added

- Add the WORKBENCH workspace and bounded REST/MCP contract for funding,
  forex comparisons, source-dated history, structured exports and accepted
  Palimpsest China economic context.
- Retain 23 additional NY Fed distribution and volume series, for 34 canonical
  instruments, and collect official ECB FX history with 29 current currencies.
- Preserve China annual-data clocks, rights, selected histories and explicit
  coverage gaps. Numerical production activation remains independently gated.

### Fixed

- Commit ECB currencies and capture evidence atomically. Reject older upstream
  dates and conflicting refreshes; read values and manifests as one generation.
- Keep exact-date currency crosses, missing legs, stale observations and revoked
  export rights explicit. Expose document-specific capture hashes and coverage.
- Advance official collection windows on each scheduled fetch, including NY Fed
  end dates. Keep each paginated request on one interval and historical backfill
  cutoffs fixed when a worker crosses a day, month or year boundary.
- Initialize missing added NY Fed fields within the supervised worker's first
  collection pass. Preserve normal due times and circuit protections; persisted
  observation coverage prevents completed groups from refreshing on every restart.

### Changed

- Align software discovery and metadata with version `0.13.0` and new corpus
  publication receipt `r10`. Existing corpus and direct-OFR dataset identities,
  values and content hashes remain unchanged.

## [0.12.6] - 2026-09-09

### Fixed

- Export successful NY Fed funding observations when collection completes and
  recover completed but unexported work after a collector restart. Preserve the
  original source, observation and collection clocks.
- Restore the authenticated private world-model delivery route after Railway
  cutover with an isolated read-only relay.

## [0.12.5] - 2026-09-08

### Added

- Add the connected research API, `research_network` MCP tool, `seiche research`
  CLI and RESEARCH workspace. All Palimpsest catalog entries retain their source
  rights, access states and clocks, alongside separately dated Seiche funding
  context and explicit routes into LiquiLens, Undertow and NarcoScope.
- Keep the connection contextual: no common score, inferred causation, training
  permission or execution authority is created.

### Fixed

- Run synchronous health validation outside the shared API request loop and
  bound PostgreSQL heartbeat connection and query waits. Preserve the existing
  readiness checks, publication-rights audit and sanitized unknown worker state.
- Use Palimpsest's published JSON registry for catalog handoffs while its native
  catalog MCP addition awaits production approval.

## [0.12.4] - 2026-09-05

### Fixed

- Batch the global money-market atlas's selected PostgreSQL histories into one
  query instead of opening a connection for each market. Keep the same knowledge
  and event cutoffs, latest-vintage selection, native histories and rights gates.
- Fall back to individual market reads when a batch fails, preserving healthy
  markets and the existing sanitized per-market fault contract. No source
  collection, response schema change or cache-policy change is introduced.
- Synchronize the Railway test gate's PostgreSQL dependency contract across its
  workflow, gate image and remote verifier.

### Changed

- Align software discovery and scientific metadata with version `0.12.4`, and
  use corpus publication receipt `r7`. Corpus version `1.0.0` and the audited
  direct-OFR dataset `0.1.0-draft` retain their existing identities and contents.

## [0.12.3] - 2026-09-05

### Added

- Deepened the existing USD money-market desk with observed-print funding
  persistence, SOFR/IORB/EFFR transmission spreads, and qualified month/quarter-end
  comparisons. Independent source clocks, missing dates and minimum sample sizes
  remain explicit in REST and the existing `money_market_context` MCP tool.
- Added signed application updates on Railway that preserve current data, bind
  the replacement deployment, and retain immutable migration and recovery history.

### Fixed

- Aligned portable recovery tools with PostgreSQL 18 and added Linux signature
  verification, including rejection of tampered approvals, to the real image test.
- Waited for documented startup readiness and completed recovery inspection while
  retaining exact identity, freshness and receipt checks.
- Copied SQLite backups in bounded batches so API metering can write between
  batches; archived completed predecessor requests before accepting new authority.

## [0.12.2] - 2026-09-05

### Fixed

- Give the Railway control API read access to its root-owned proposal and journal
  directories so metadata validation, durable submission, and exact replay work
  under the actual runtime UID. Root remains the only journal writer; signed
  operation, release, deployment, and freshness checks are unchanged.
- Exercise submission, fsync, root promotion, replay, and attempted journal
  mutation across real Linux UID boundaries in CI. This covers the permission
  failure that same-user tests could not detect.

## [0.12.1] - 2026-09-05

### Added

- Added an exact-SHA, project-scoped Railway stateful control transport for
  domainless shadows, read-only cutover candidates, writer activation, native
  backup proof, locked off-site recovery export, and post-cutover monitoring.
- Added a public agent-evidence route visualization that distinguishes evidence
  discovery, policy evaluation, receipts, and broker-owned execution controls.

### Fixed

- Accepted the narrowly bounded FRED IORB scheduled-effective-date convention
  without permitting arbitrary future evidence clocks; the prior collection
  timestamp remains the evidence clock and all other future values fail closed.
- Bound archive runtime identity to verified release receipts, aligned the
  PostgreSQL client ABI, corrected shadow entrypoint dispatch, normalized empty
  Railway domain wrappers, retried transient read-only status polls, and
  required populated databases before shadow or candidate acceptance.

### Security

- Kept Hetzner as sole writer through three independently receipted shadows.
  Railway activation requires an exact candidate receipt, a short-lived signed
  grant, authenticated edge proof, recovery evidence, and an explicit host
  authority acknowledgement; no payment or agent route gains order authority.

## [0.12.0] - 2026-09-02

### Added

- Added the Market Atlas and its structured, rights-aware public corpus with
  bounded snapshot cursors, explicit evidence states, and MCP exploration.
- Added contextual share routes and content-addressed cards so a shared market
  view retains its own evidence context instead of collapsing to the homepage.
- Added exact snapshot hydration, a prebuilt deep cache, and Palimpsest China
  evidence-lake intake with explicit provenance and activation boundaries.
- Added an external watchdog for LiquiLens runner-maintenance debt, including
  source-bound status ingestion, deadline escalation, and recovery proof.
- Added a deterministic `seiche.risk-context.v1` REST/MCP projection for Trade
  Safety integrations. It reads only a completed cache, repeats rights and
  clock validation, and carries regime, index, coverage, staleness counts, and
  conservative snapshot/evidence clocks.
- Added the private Agent Room preview: five bearer-identity REST/MCP
  capabilities, Ed25519 client signatures, server co-signatures, immutable
  membership, optimistic sequence control, nonce replay defense, bounded
  rights-aware evidence metadata, and a verified per-room hash chain.

### Changed

- Bound Railway release gates, snapshot prebuilds, runtime roots, deployment
  logs, and recovery handoffs to exact source and OIDC-attested receipts.
- Bounded production snapshot refresh cost and strengthened market-corpus
  readability, publication receipts, and public discovery contracts.
- Advanced the canonical application, package, MCP, OpenAPI, citation, and
  scientific metadata identity together to `0.12.0`; the independent market
  corpus remains version `1.0.0`.

### Security

- Added root-sealed release, recovery, and watchdog receipts with exact-SHA
  admission, transactional installation, and fail-closed authority checks.
- Kept the Trade Safety projection metadata-only, derived, non-executable, and
  ineligible for real-money use. It performs no request-time collection,
  fitting, network, notary, or broker work. It does not inspect the attestation
  ledger or treat a separately verified stream attestation as per-order
  execution authority.
- Kept Agent Room permanently outside order, execution, payment, settlement,
  and custody authority. Anonymous and x402 callers cannot discover it; actor
  identity comes only from a verified bearer, payloads reject secret-shaped and
  executable fields, and the dedicated owner-only SQLite database is captured
  through online backup and isolated restore verification.
- Kept protected exports, restricted sources, incomplete evidence, and
  cross-product health claims outside publication authority.

## [0.11.1] - 2026-08-24

### Fixed

- Restored the literal `mcp-name: io.github.beepboop2025/seiche` ownership
  marker in the PyPI long description and added a release regression contract
  so the official MCP Registry can validate the package namespace.
- Synchronized the hosted runtime, Python package, MCP server card, AI catalog,
  and citation metadata on the superseding `0.11.1` patch identity. The
  immutable `0.11.0` artifacts remain available as historical receipts.
- Made both static publishers fail closed before their first public write until
  the pinned signed tag, exact wheel and source-archive bytes, fault-free hosted
  runtime, and matching MCP discovery record all exist.
- Published the complete anonymous MCP inventory in the AI catalog: eleven
  tools, four prompt templates, and an explicit zero-resource boundary.

## [0.11.0] - 2026-08-22

### Added

- Repository security, contribution, conduct, and maintainer-governance policies.
- Structured issue forms, a pull-request checklist, CODEOWNERS, and Dependabot
  configuration for Python, npm, and GitHub Actions dependencies.
- OpenBB provider/router packaging; hosted MCP client configurations; and
  copy-paste Python, R, and JavaScript world-markets clients.
- A signed-release/OIDC OpenBB publication workflow, exact provider artifact
  verifier, clean wheel/sdist smoke gates, and official listing packet.
- A commit-pinned research notebook and rights-reviewed direct-OFR distribution
  kit with Hugging Face, Kaggle, Croissant, Frictionless, DCAT 3, RO-Crate 1.3,
  and DOI-free DataCite metadata.
- Distroless multi-platform container packaging, Compose hardening, GHCR
  provenance/SBOM publication, citation metadata, and a receipt-backed external
  submission ledger.
- A same-origin MCPub compatibility document at `/.well-known/mcp.json`, ready
  for receipt-gated directory submission after the release reaches production.

### Changed

- Expanded continuous official-source ingestion, readiness evidence, backup and
  restore verification, deploy handoff checks, and source-worker supervision.
- Advanced the NY Fed backfill generation so existing installations collect
  full SOFRAI averages/index history once, without reinterpreting prior markers.
- Published accurate live MCP-directory ownership/freshness records and kept
  external OpenBB, dataset, catalog, OpenAI, and DOI claims receipt-gated.
- Bound Python, MCP, AI-catalog, citation, container, and scientific metadata to
  one `0.11.0` release identity.
- Moved Python packaging to a pinned, reproducible Hatchling backend and made
  CI compare independently timestamp-perturbed wheel and source builds before
  PyPI publication; exact artifact allowlists, wheel RECORD validation, and
  PEP 639 AGPL-file verification run again on immutable PyPI bytes.
- Migrated `openbb-seiche` to standardized PEP 621/639 metadata with a pinned
  Poetry Core backend, reproducible independent-tree builds, and exact PyPI
  inventory reconciliation under per-version publication concurrency.
- Required every signed-tag publisher to prove the release commit is on `main`,
  carried build-once multi-platform OCI bytes through source-free scan and GHCR
  publication jobs, and added pinned native Kaggle metadata/inventory validation
  alongside the Hugging Face schema gate.
- Made the canonical direct-OFR DCAT URLs deployable, added pinned native
  research-metadata and Zenodo-schema gates, and normalized machine-readable
  media and license identifiers.
- Kept scheduled dispatches on the static-publish path and taught the production
  poller to treat only exact desk-authored, content-only commits as non-release
  updates; mixed or code changes still require the signed release path.
- Made least-privilege market backups compatible with a service that lacks
  `CAP_CHOWN`, while retaining backup freshness and restore-receipt gates.

### Security

- Pinned third-party GitHub Actions to immutable commit SHAs.
- Declared least-privilege read permissions for workflows that previously
  relied on the repository's default token policy.
- Replaced request-derived dispatch paths with enumerated regular-file lookup,
  sanitized attestation storage failures, and bounded public history reads.
- Removed generated passwords and bearer tokens from CLI output in favor of
  atomic, non-overwriting, mode-`0600` credential handoff files.
- Required the pinned release author plus SSH-signed commit and annotated tag
  before PyPI, GHCR, or MCP publication receives authority.
- Replaced self-asserted attestation keys with a release-pinned trust set,
  rejected orphan/duplicate/mismatched evidence, published both OTS proof
  fragments, and reserved "Bitcoin confirmed" for canonical Core-header checks.
- Split package build, pristine-source verification, executable smoke, and OIDC
  publication across isolated runners; bound every publisher to an external SSH
  fingerprint, removed persisted checkout credentials, and kept source checkouts
  out of MCP/container attestation authority domains.

## [0.10.1] - 2026-08-22

### Changed

- Synchronized package, hosted runtime, MCP Registry, AI catalog, publishing
  documentation, and version-contract tests on the `0.10.1 estuary` identity.
- Kept the PyPI stdio package and the eleven-tool public MCP surface on the same
  immutable version.

## [0.10.0] - 2026-08-22

### Added

- Deep public money-market workspaces and AI-citable money, foreign-exchange,
  capital-market, oil-funding, and FX-materials context.
- Versioned world-market evidence contracts with canonical citations, source
  clocks, rights status, and explicit limitations.
- Official MCP Registry and cross-product discovery metadata for the public
  Seiche tool surface.

### Changed

- Expanded publication, editorial, and investigation surfaces while preserving
  deterministic evidence and training boundaries.
- Strengthened ingestion, collector, shared-host admission, backup, restart,
  payment, and release-controller behavior.

### Security

- Added signed-release policy, trusted-main host release control, release-atomic
  activation, sandbox hardening, and private Telegram subscription handling.

## [0.9.1] - 2026-08-08

### Changed

- Published the construction-point-in-time evidence boundary and aligned public
  MCP/catalog descriptions with the shipped surface.

[Unreleased]: https://github.com/beepboop2025/seiche/compare/v0.13.13...HEAD
[0.13.13]: https://github.com/beepboop2025/seiche/compare/v0.13.12...v0.13.13
[0.13.12]: https://github.com/beepboop2025/seiche/compare/v0.13.11...v0.13.12
[0.13.11]: https://github.com/beepboop2025/seiche/compare/v0.13.10...v0.13.11
[0.13.10]: https://github.com/beepboop2025/seiche/compare/v0.13.9...v0.13.10
[0.13.9]: https://github.com/beepboop2025/seiche/compare/v0.13.8...v0.13.9
[0.13.8]: https://github.com/beepboop2025/seiche/compare/v0.13.7...v0.13.8
[0.13.7]: https://github.com/beepboop2025/seiche/compare/v0.13.6...v0.13.7
[0.13.6]: https://github.com/beepboop2025/seiche/compare/v0.13.5...v0.13.6
[0.13.5]: https://github.com/beepboop2025/seiche/compare/v0.13.4...v0.13.5
[0.12.6]: https://github.com/beepboop2025/seiche/compare/v0.12.5...v0.12.6
[0.12.5]: https://github.com/beepboop2025/seiche/compare/v0.12.4...v0.12.5
[0.12.4]: https://github.com/beepboop2025/seiche/compare/v0.12.3...v0.12.4
[0.12.3]: https://github.com/beepboop2025/seiche/compare/v0.12.2...v0.12.3
[0.12.2]: https://github.com/beepboop2025/seiche/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/beepboop2025/seiche/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/beepboop2025/seiche/compare/v0.11.1...v0.12.0
[0.11.1]: https://github.com/beepboop2025/seiche/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/beepboop2025/seiche/compare/v0.10.1...v0.11.0
[0.10.1]: https://github.com/beepboop2025/seiche/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/beepboop2025/seiche/compare/v0.9.1...v0.10.0
[0.9.1]: https://github.com/beepboop2025/seiche/releases/tag/v0.9.1
