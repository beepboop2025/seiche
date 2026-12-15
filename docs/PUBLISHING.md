# Publishing Seiche release surfaces

## 0.16.21 state bond desk, weekday freshness and pending reuse basis successor

The 15 December candidate carries, by the owner's decision of 15 December,
the RBI state government securities refresh (#464), weekday freshness for
daily money-market sources and the home page's connected upgrades block
(#485, as two commits), the crypto collector fix (#462), the CAESar fit reuse
(#453), the pending reuse basis, history windows and the `/demo/` page
(#493), the empty GIFT City calculator (#494), the research network's
NarcoScope handoff (#495), the Lab card (#490), the edge Worker's dark
last-good fallback (#475), lenis 1.3.30 (#483) and a CodeQL test fix. The
package version is `0.16.21`. Version metadata is preparation only: require
the exact signed runtime release (a new owner-signed Hetzner grant for this
code), the normal full-suite and recovery gates, the immutable PyPI receipt
and the registry receipt.

The Market Atlas corpus catalog entry stays at version `1.0.1`, and no new
corpus version tag is needed: the gate binds the entry, less its publication
receipt, to the signed tag named by its version, `market-corpus-v1.0.1` on
`4aecda69` is an ancestor of this release, and that part of the entry is
unchanged. Preserve `market-corpus-v1.0.0` on `43fcb34a` and
`market-corpus-v1.0.1` on `4aecda69`.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r60`, for this successor.
Preserve r59 on `2adcb2a4`. Corpus observations, counts, hashes and rights are
unchanged. Sign r60 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r60 on the same
commit as `v0.16.21`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r59
on `2adcb2a4` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

#464 adds one network read and one runtime file. The legacy source worker
fetches RBI's press release index at `https://www.rbi.org.in` every six hours
(a 10-second timeout; 30 minutes after a failed check, which only logs
"RBI state auction refresh failed" and raises no public fault) and writes
`rbi-sdl/publication.json` under the runtime data directory, where
`/api/v2/india-sdl` reads it beside the packaged history. No route, schema,
Caddyfile or unit file changes. Within six hours of the release,
`/api/v2/india-sdl` should list auctions newer than 17 November 2026.

#493 changes what the source-rights, money-market and Market Atlas reads
return, not the advertised MCP surface: the source-rights output carries
`reuse_basis` and `reuse_basis_status: pending_written_review` in place of the
quoted owner line, and money-market and Market Atlas cards carry
`robust_z_window` and `percentile_window`, with the 1-year z and the 3-year
percentile withheld below 28 elapsed days of history or the engine's minimum
count. A served statistic that rested on about six weeks of data now reads
as insufficient. `tools/list`, `prompts/list` and `initialize` (less the
version) are identical to 0.16.20 on every surface, and the metadata hygiene
gate passes. `/demo/` is a static page in `frontend/public`, carried by the
FULL publication; it is not in the sitemap.

#475 changes only `services/agent-network/edge`, which no workflow deploys:
the Worker is deployed by hand with wrangler, and the 13 December release
plan records it live from `d696f891` (the pull request's head, fallback on
for at most 72 hours) since 25 November. Merging it deploys nothing. #490 is
already live in the fleet's copy of the Seiche bot; this release folds it
into the canonical source. Not in this release: #473 (owner, 13 December),
#470 and #484 (together, in a later release), and #482 (its pins first).

## 0.16.20 release fixes, Telegram Mini App page and compact data_health successor

The 8 December candidate carries the 0.16.20 release fixes (#489: the
artifact verifier's `Requires-Dist` order and publish-mcp's recovery
verifier, both already owner-signed as `v0.16.19-workflow.1` and
`v0.16.19-workflow.2`, and OpenSSL 4.0.4 in both container image roots),
the Telegram Mini App page at `/tg/` (#491) and the compact `data_health`
default (#488), all three by the owner's decision of 8 December. The package
version is `0.16.20`. Version metadata is preparation only: require the exact
signed runtime release (a new owner-signed Hetzner grant for this code), the
normal full-suite and recovery gates, the immutable PyPI receipt and the
registry receipt.

The Market Atlas corpus catalog entry stays at version `1.0.1`, and no new
corpus version tag is needed: the gate binds the entry, less its publication
receipt, to the signed tag named by its version, `market-corpus-v1.0.1` on
`4aecda69` is an ancestor of this release, and that part of the entry is
unchanged. Preserve `market-corpus-v1.0.0` on `43fcb34a` and
`market-corpus-v1.0.1` on `4aecda69`.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r59`, for this successor.
Preserve r58 on `4573facb`. Corpus observations, counts, hashes and rights are
unchanged. Sign r59 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r59 on the same
commit as `v0.16.20`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r58
on `4573facb` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

#491 adds one `/tg/*` rule to `frontend/public/_headers` and teaches the
release seal, `ops/release/frontend_site_proof.py`, to accept exactly that
rule. The seal is one of the gates the full publication controller pins by
hash, so this release needs the matching pinned controller rebuild
([frontend publication](FRONTEND-PUBLICATION.md)): the FULL publication
prepares a controller from this exact source and recomputes its gate hashes,
and a controller built for 0.16.19 stops with "Publication verifier changed;
update the reviewed controller". The frontend-only route cannot carry the
rule or the page, because its verifier refuses `_headers` and
`frontend/public/tg/` changes. After the first FULL publication,
`https://seiche.info/tg/` answers 200 with the Mini App policy and no
`X-Frame-Options`, and every other path keeps `X-Frame-Options: DENY` and
`frame-ancestors 'none'`.

#488 changes the advertised MCP surface for `data_health` only: an optional,
bounded `detail` argument, a longer description and one `outputSchema` success
arm per selection. The metadata hygiene gate passes on it. The agent-network
freshness probe asks for `detail: "full"` only when the server advertises the
selector, so it keeps every row with either server; until the agent network is
redeployed with #488, its native call against this release gets the summary
and reports `seiche_provenance_missing_or_out_of_bounds` (unknown, never
fresh). REST `/api/health` is unchanged.

#489's OpenSSL re-pin changes the root `Dockerfile`, which builds the container
published to GHCR; the Hetzner release image is built from its fixed
dependency image and does not read that file. GHCR serves 0.16.18 until this
release's container publishes. Not in this release: #485, #490, #475, #473 and
#464.

The candidate also reads H.10 under the declarations the Board has published
since 8 December 2026 (`1cfe8b55`, committed on this branch on 13 December).
That day's package declares every H.10 series `CURRENCY` `NA` and `UNIT`
`Number`, and 0.16.19 refuses it, as designed, so the live board shows one
fault, `fed_h10` `VALIDATION_ERROR`, until this release runs. The change moves
the pins the two H.10 readers check; it rewrites no stored row. A routine
`fed_h10` run restates the rows inside its 45-day window as new vintages with
the same values; older rows keep their earlier evidence until a backfill
re-reads `fed_h10` (see `docs/MARKET_PACKS.md`). An H.10 capture stored under
the earlier contracts is withheld until a refresh, never relabelled. Before
release, expect 0.16.19 to report that one fault and no other; after release,
expect `faults: []` only after the first routine `fed_h10` run under this
release.

`ops/release/tests/test_native_migration_publication.py` pins `1cfe8b55`, the
H.10 commit and now the last `backend/seiche` change on this branch, in place
of the release metadata commit `14c66cf8`. Any later `backend/seiche` change,
and any rewrite of the pinned commit, moves it again.

## 0.16.19 one simple menu, MCP GET retry and usage counts successor

The 30 November candidate carries the one simple menu shared with LiquiLens
and Undertow (#480) and the use-cases wording on LiquiLens research screens
(#479), by the owner's decision of 28 November; the SSE `retry` field on the
MCP GET channel (#481), by her decision of 29 November; and cookieless,
personless usage counts on seiche.info and the hosted MCP route (#486),
approved for Seiche on 30 November. The package version is `0.16.19`.
Version metadata is preparation only: require the exact signed runtime
release (a new owner-signed Hetzner grant for this code), the normal
full-suite and recovery gates, the immutable PyPI receipt and the registry
receipt.

The Market Atlas corpus catalog entry stays at version `1.0.1`, and no new
corpus version tag is needed: the gate binds the entry, less its publication
receipt, to the signed tag named by its version, `market-corpus-v1.0.1` on
`4aecda69` is an ancestor of this release, and that part of the entry is
unchanged. Preserve `market-corpus-v1.0.0` on `43fcb34a` and
`market-corpus-v1.0.1` on `4aecda69`.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r58`, for this successor.
Preserve r57 on `7c0eb9a2`. Corpus observations, counts, hashes and rights are
unchanged. Sign r58 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r58 on the same
commit as `v0.16.19`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r57
on `7c0eb9a2` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

The site loader `/seiche-web.js` (#486) sends page counts only through the
same-origin `/e/` relay, a Worker route on `seiche.info/e/*` that is deployed
outside this repository; `https://seiche.info/e/static/array.js` must answer
200 before the first FULL publication with the loader, and until it does the
loader's requests fail quietly. `ops/Caddyfile` needs no change, because no
route is added on api.seiche.info. MCP usage capture starts only where the
runtime has the `posthog` package and a `phc_` project token
(`POSTHOG_PROJECT_TOKEN` or `POSTHOG_PROJECT_TOKEN_FILE`); without either it
stays off, and the advertised MCP surface is the same either way. The Hetzner
release image is built on a fixed dependency image and the runtime controller
sets a fixed environment, so on the hosted route capture stays off until a
reviewed runtime kit provides both. #480 puts the menu on the static pages
that `scripts/research_shell.py` manages and on the pages rendered at publish
time; the three use-case guides under `/use-cases/` keep their own navigation,
their bytes held to their Google-Extended review, and #486 leaves the loader
off them and off `money-markets/` on purpose. #481 keeps the `stateless`
identity that `ops/deploy/external-smoke-routes.txt` checks. Not in this
release: #485, #475, #473, #464, #462 and #453.

`ops/release/tests/test_native_migration_publication.py` pins the release
metadata commit, the last `backend/seiche` change on this branch. Any later
`backend/seiche` change, and any rewrite of the pinned commit, moves it again.

## 0.16.18 indexing fixes and weekly note successor

The 27 November candidate carries the sitemap and homepage indexing fixes
(#477, at `703c4e80`) and the Seiche weekly note (#478), switched on by the
owner's decision of 27 November. Each sitemap date comes from the page's own
artifact, the sitemap lists only pages that allow indexing, the homepage links
the published record, and the weekly note publishes a facts-only page for each
issue Monday once every gate passes (`seiche.weekly_note.ENABLED = True`,
`WEEKLY_LISTED = true`). The package version is `0.16.18`. Version metadata is
preparation only: require the exact signed runtime release (a new owner-signed
Hetzner grant for this code), the normal full-suite and recovery gates, the
immutable PyPI receipt and the registry receipt.

The Market Atlas corpus catalog entry stays at version `1.0.1`, and no new
corpus version tag is needed: the gate binds the entry, less its publication
receipt, to the signed tag named by its version, `market-corpus-v1.0.1` on
`4aecda69` is an ancestor of this release, and that part of the entry is
unchanged. Preserve `market-corpus-v1.0.0` on `43fcb34a` and
`market-corpus-v1.0.1` on `4aecda69`.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r57`, for this successor.
Preserve r56 on `b7c1afe8`. Corpus observations, counts, hashes and rights are
unchanged. Sign r57 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r57 on the same
commit as `v0.16.18`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r56
on `b7c1afe8` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

#477 removes 48 URLs from the published sitemap on purpose: the 47 `/views/`
share-card pages and `/referee`, which are still served and declare noindex. A
continuity check of the first live sitemap must allow exactly those 48. The
funding API card in the generated connected-upgrades block still links
`/developers.html`: `703c4e80` reverts the regeneration that fixed it, because
Seiche's copy of that block shows the live release from `/api/health` and the
regeneration dropped that line. Every build with the weekly note on reads
`https://seiche.info/weekly/notes.json`; on 27 November it and `/weekly/`
answered 404 on seiche.info and seiche.pages.dev. A note is due from Monday
12:00 UTC for the Monday to Friday before it, and the first is the note dated
2026-11-30 (`FIRST_ISSUE`): a build before 30 November 12:00 UTC adds nothing
and logs `before_first_issue`, and the first build from that time starts the
archive with the note dated 2026-11-30 (observations of 23 to 27 November) if
its gates pass. Not in this release: #475, #473, #464, #462 and #453.

`ops/release/tests/test_native_migration_publication.py` pins the release
metadata commit, the last `backend/seiche` change on this branch. Any later
`backend/seiche` change, and any rewrite of the pinned commit, moves it again.

## 0.16.17 G.17 2022 base successor

The 25 November candidate reads G.17 industrial production in its new base
(#476). The Board's annual revision of 24 November 2026 rebased the total
index `IP.B50001.S` from 2017 = 100 to 2022 = 100 and revised its history; the
`fed_g17` adapter and the `INDPRO` capture now pin `Index:_2022_100`, and a
package that still declares the 2017 base fails closed. The package version is
`0.16.17`. Version metadata is preparation only: require the exact signed
runtime release (a new owner-signed Hetzner grant for this code), the normal
full-suite and recovery gates, the immutable PyPI receipt and the registry
receipt.

The Market Atlas corpus catalog entry stays at version `1.0.1`, and no new
corpus version tag is needed: the gate binds the entry, less its publication
receipt, to the signed tag named by its version, `market-corpus-v1.0.1` on
`4aecda69` is an ancestor of this release, and that part of the entry is
unchanged. Preserve `market-corpus-v1.0.0` on `43fcb34a` and
`market-corpus-v1.0.1` on `4aecda69`.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r56`, for this successor.
Preserve r55 on `4aecda69`. Corpus observations, counts, hashes and rights are
unchanged. Sign r56 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r56 on the same
commit as `v0.16.17`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r55
on `4aecda69` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

#476 changes the pins the two G.17 readers check; it rewrites no stored row. A
routine `fed_g17` run restates only the months inside its 400-day window as
new vintages; an older stored month keeps its 2017-base vintage until a
backfill re-reads `fed_g17`, and `seiche market-backfill --market US-USD`
skips `fed_g17` while `US-USD--fed_g17.done` exists (see
`docs/MARKET_PACKS.md`). Before release, check that every stored `fed_g17`
month falls inside the first routine run's window, or plan that backfill. Not
in this release: #475, #473, #464, #462 and #453.

`ops/release/tests/test_native_migration_publication.py` pins the release
metadata commit, the last `backend/seiche` change on this branch. Any later
`backend/seiche` change, and any rewrite of the pinned commit, moves it again.

## 0.16.16 DONIA, MCP metadata and Market Atlas catalog successor

The 24 November candidate shows CBUAE DONIA as stale, not as a fault, while
the publisher refuses automated access, and stops recording a lost commit race
between the API's board build and the source worker as a source fault (#472);
accepts the reviewed research-data 1.3.0 contract in the agent gateway, makes
`llms.txt` state what the website and REST API serve and replaces the
early-warning product copy (#474); and describes MCP tools by role, gated by a
metadata hygiene test (#471). The package version is `0.16.16`. Version
metadata is preparation only: require the exact signed runtime release (a new
owner-signed Hetzner grant for this code), the normal full-suite and recovery
gates, the immutable PyPI receipt and the registry receipt.

The Market Atlas corpus catalog entry moves to version `1.0.1`. Commit
`e720a9e9` changed its title in 0.16.15 without a version change, so the entry
no longer equalled the one at the signed tag `market-corpus-v1.0.0` and the
publication gate refused the website publication. The gate binds the entry,
less its publication receipt, to the signed tag named by its version: sign
`market-corpus-v1.0.1` on the same commit as `v0.16.16`, and preserve
`market-corpus-v1.0.0` on `43fcb34a`. The `/.well-known/mcp.json` corpus
listing says `1.0.1` as well, because the gate requires the live discovery
version to equal the catalog's. The MCP Registry listing for
`io.github.beepboop2025/seiche-market-corpus` is published from
financial-evidence-skills, not from this repository.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r55`, for this successor.
Preserve r54 on `2a81c0f0`. Corpus observations, counts, hashes and rights are
unchanged. Sign r55 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r55 on the same
commit as `v0.16.16`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r54
on `2a81c0f0` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

The agent gateway in `services/agent-network` serves the 1.3.0 contract only
after that service is deployed from this release. The Telegram bot that runs
is fleet-bots `bots/seiche_bot.py`, which needs the same share-text edit as
`bot/seiche_bot.py`. Not in this release: #464, #453, #462 and #473.

`ops/release/tests/test_native_migration_publication.py` pins the release
metadata commit, the last `backend/seiche` change on this branch. Any later
`backend/seiche` change, and any rewrite of the pinned commit, moves it again.

## 0.16.15 free-access and website successor

The 23 November candidate removes Seiche's dormant paid tiers, provisioning
webhook and x402 hook (#444, #445), takes the em dash out of the MCP server
title (#447), renders the four publish-time pages in the family shell (#450,
#465) and ships the website batch and the source-rights copy (#443, #318,
#446, #448, #451, #466) with the owner's 0.16.15 copy decisions. The package
version is `0.16.15`. Version metadata is preparation only: require the exact
signed runtime release (a new owner-signed Hetzner grant for this code), the
normal full-suite and recovery gates, the immutable PyPI receipt and the
registry receipt.

The RBI SDL auction refresh (#464) is not in this release. It fails the
market contracts gate and moves to the next runtime release.

`ops/Caddyfile` drops `/api/provision` from the MCP routes and the payment and
webhook signature headers from its CORS lists (#445). The production edge
takes the same edit after the cutover, followed by a Caddy reload. No
`SEICHE_X402_*` variable was set in any deployment, and nothing reads
`SEICHE_PROVISION_SECRET` any more: remove it from the runtime environment if
it is present.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r54`, for this successor.
Preserve r53 on `26e0e053`. Corpus observations, counts, hashes and rights are
unchanged. Sign r54 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r54 on the same
commit as `v0.16.15`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r53
on `26e0e053` cannot serve this release. The runtime source and the
publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

`ops/release/tests/test_native_migration_publication.py` pins the release
metadata commit, the last `backend/seiche` change on this branch. Any later
`backend/seiche` change, and any rewrite of the pinned commit, moves it again.

## 0.16.14 rates desk and MCP presentation successor

The 15 November candidate adds official rates research (ECB government spot
curves, the €STR distribution and compounded averages, Bank of Canada
references) on `/api/v2/rates` and five `money_market_context` sections, opens
the funding desk on dated observations, appends the evidence presentation text
block to MCP results, shows Funding Pop as research only on the MCP and in
alerts, hardens the desk bot's state writes, retries timed-out MCP Registry
receipt reads, completes the `/markets/` Dataset metadata and moves three
dependency pins. The package version is `0.16.14`. Version metadata is
preparation only: require the exact signed runtime release (a new owner-signed
Hetzner grant for this code), the normal full-suite and recovery gates, the
immutable PyPI receipt and the registry receipt.

The new rates adapters append to and backfill the existing production store.
Never replace production observations with a development snapshot (#439). The
desk bot ships through the fleet-bots sync and installer, not this runtime
cutover (#412).

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r53`, for this successor.
Preserve r52 on `e3dc734`. Corpus observations, counts, hashes and rights are
unchanged. Sign r53 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. Sign r53 on the same
commit as `v0.16.14`: the publication gate admits a receipt tag only on the
workflow commit, the signed release commit or its reviewed descendant, so r52
on `e3dc734` cannot serve this release. The runtime source and the publication
source are the same commit, so no source bridge is used. Run a FULL publication
from this source before any static-only publication.

`ops/release/tests/test_native_migration_publication.py` pins a commit whose
`backend/seiche` equals the checkout's. A commit cannot name itself, so the pin
moves in its own commit after the last `backend/seiche` change, as it did for
0.16.13; any later `backend/seiche` change, and any rewrite of the pinned
commit (for example re-signing it), moves it again.

The package build backend is hatchling 1.33.0 (#373). The `v0.16.14` PyPI
build installs the pins in `backend/pyproject.toml`, and the release's own
artifact verifier requires the wheel generator `hatchling 1.33.0`.


## 0.16.13 SDL desk and board-build successor

The 12 November candidate adds the India state government securities (SDL)
auctions desk (`money_market_context` section `india_states` and
`GET /api/v2/india-sdl`), read from a committed RBI pack that ships in the wheel
and the sdist as reviewed package data. It runs every blocking board-rebuild
stage on one dedicated thread, stops pointing agents at a tool this release does
not serve, stops implying a paid MCP tier, and keeps collection internals out of
the public Caddyfile comments. The package version is `0.16.13`. Version
metadata is preparation only: require the exact signed runtime release (a new
owner-signed Hetzner grant for this code), the normal full-suite and recovery
gates, the immutable PyPI receipt and the registry receipt.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r52`, for this successor.
Preserve r51 on `a4922dc1`. Corpus observations, counts, hashes and rights are
unchanged. Sign r52 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. The runtime source and
the publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.

`ops/release/tests/test_native_migration_publication.py` pins a commit whose
`backend/seiche` equals the checkout's. A commit cannot name itself, so the pin
moves in its own commit after the last `backend/seiche` change, as it did for
0.16.12; any later `backend/seiche` change moves it again.


## 0.16.12 original-publisher successor

The 9 November candidate reads 56 of the 76 withheld FRED series from their
original publishers (the Federal Reserve Board's release packages, the NY Fed,
Treasury, BEA, BLS, the ECB and the Bank of England) and the eleven
country-funding OECD rates from the OECD's own API, and records the owner's four
2026-11-08 source-use decisions. Policy `seiche.public-source-rights.2026-11-09`
replaces the all-or-nothing legacy gate: an engine output is public only when
every input it reads is allowed. The eight free substitutes are built and
labelled but serve nothing, and the three projection MCP tools stay closed. The
package version is `0.16.12`. Version metadata is preparation only: require the
exact signed runtime release (a new owner-signed Hetzner grant for this code),
the normal full-suite and recovery gates, the immutable PyPI receipt and the
registry receipt.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r51`, for this successor.
Preserve r50 on `1f551113`. Corpus observations, counts, hashes and rights are
unchanged. Sign r51 only after the exact new runtime and corpus evidence pass
their ordinary checks; declaration is not publication. The runtime source and
the publication source are the same commit, so no source bridge is used. Run a
FULL publication from this source before any static-only publication.


## 0.16.11 static source-rights successor

The 1 November candidate makes every static board file carry exactly what its
API route may serve. While the legacy routes are withheld, the published
overview, public summary and Book files carry the source-rights restriction,
and the prerendered home page, link cards and the Book render the withheld
state. It also carries the RBI outstanding-row and auction-clock reads, the
Fed CP intermittent-publication freshness policy and the moved recovery
schedule. The package version is `0.16.11`. Version metadata is preparation
only: require the exact signed runtime release, the normal full-suite and
recovery gates, the immutable PyPI receipt and the registry receipt.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r45`, for this successor.
Preserve r44 on the accepted 0.16.10 source. Corpus observations, counts,
hashes and rights are unchanged. Sign r45 only after the exact new runtime and
corpus evidence pass their ordinary checks; declaration is not publication.
Run a FULL publication from this source before any static-only publication,
because a static run reuses the mirror's existing board files.


## 0.16.10 source-rights successor

The 28 October candidate narrows hosted and stdio discovery to eight research
tools and makes legacy forecasts and backtests unavailable for all callers.
Version metadata is preparation only: require the exact signed runtime release,
normal full-suite and recovery gates, immutable PyPI receipt and registry receipt.
Do not claim a published 0.16.9 package contains the new tool contract. No corpus
bytes or historical directory receipts are changed by this release.

The catalog declares a fresh publication binding,
`market-corpus-receipt-corpus-7cb1695c6affa707-r44`, for this successor. Preserve
r43 on the accepted 0.16.9 source. The r44 change leaves all corpus observations,
counts, hashes and rights unchanged. Sign r44 only after the exact new runtime
and corpus evidence pass their ordinary checks; declaration is not publication.


## 0.16.9 collector and System-panel successor

The 25 October 2026 candidate includes the signed Brotli library backports,
bounded native CI timing, and consistent recovery source enumeration. Its
package version is `0.16.9`; its new immutable corpus receipt is
`market-corpus-receipt-corpus-7cb1695c6affa707-r43`. Corpus bytes, counts, hashes
and version remain unchanged. Scientific metadata records the preparation
date, not evidence of publication. Preserve the existing `v0.16.7` and r41
tags. Qualify the exact signed candidate, then follow the application-update
procedure with the current accepted parent, fresh recovery and a strict
monitor. Create the new release and receipt tags after runtime and corpus
verification. Accept actual publication output before restoring its schedules.

## 0.16.7 publication reliability successor

The 24 October 2026 candidate declares the publisher's PyYAML test dependency,
binds the catalog and release fixtures to package version `0.16.7`, and preserves
complete native distribution test output. Its new immutable receipt is
`market-corpus-receipt-corpus-7cb1695c6affa707-r41`; corpus bytes, counts, hashes
and version remain unchanged. Preparation is not deployment or publication.
Qualify the exact signed source, then follow the application-update procedure
with fresh recovery and a strict parent monitor. Create the new release and
receipt tags only after the corresponding runtime and corpus verification.
Accept new STATIC and FULL publication runs before restoring their schedules.

## 0.16.6 upstream access successor

The 20 October 2026 candidate preserves upstream access restrictions and exposes
failed FRED refreshes even when dated cached observations remain available. The
backend package version is `0.16.6`; the catalog declares the new immutable
receipt `market-corpus-receipt-corpus-7cb1695c6affa707-r40`. Corpus bytes and
version remain unchanged. Scientific metadata records preparation, not evidence
of publication. Follow the application-update procedure with the actual current
parent, fresh recovery and strict monitor. The agent-network gateway receives
its change through a separate staged, exact-source release. Never retry denied
access or substitute another source to evade its permission boundary.

## 0.16.5 agent infrastructure successor

The 17 October 2026 candidate adds bounded India MCP views and preserves
operator attribution across Undertow outcome extensions. The backend package
version is `0.16.5`; the catalog declares the new immutable receipt
`market-corpus-receipt-corpus-7cb1695c6affa707-r36`. Corpus bytes and version are
unchanged. Follow the application-update procedure with the actual current
parent, fresh recovery and strict monitor; candidate metadata is not publication.
The agent-network service retains its independently deployed streaming features
and receives its dependency patch through a separate exact-source release.

## 0.16.4 readiness successor

The 14 October 2026 candidate updates editorial date labels, the latest-article
description and non-missing observation freshness. Its package version is
`0.16.4`, and its catalog declares the new immutable receipt
`market-corpus-receipt-corpus-7cb1695c6affa707-r35`. Existing corpus bytes and
version remain unchanged. Scientific metadata uses the candidate preparation
date; it is not evidence of deployment or publication.

Follow the application-update runbook below with the current accepted parent
and fresh recovery proof. Never reuse the historical source IDs, version tags
or receipt examples in the older release notes as authority for this successor.
The original receipts and interrupted generated editions remain intact.

## Historical 0.16.2 release notes

This runbook covers **0.16.2 estuary**, the reviewed search-policy, dated-answer
and paper-allocation successor. Google grounding/training remains restricted to
three reviewed original explanations; source data and archives stay excluded.
The [policy review](GOOGLE-EXTENDED-POLICY.md) records that scope, and the inherited
[country source review](COUNTRY_FUNDING.md) records country coverage and rights.
This successor requires a full application release with existing data preserved.
Scientific metadata uses the candidate preparation date, 2026-10-07; it does not
establish publication. Signed tags, package bytes, deployment identity and recovery
acceptance remain unbound until their original release gates pass.
Existing nullable
canonical publication clocks and the bounded
[NY Fed history import](NYFED-HISTORY-IMPORT.md) remain unchanged. The successor
must audit the current store and complete a fresh recovery after activation;
the completed historical import must not be replayed. Palimpsest numerical
China activation retains its independent offline acceptance and durability
requirements. Verify deployment and availability from exact-source receipts.

## Contextual link cards

The full static publisher runs `python -m seiche.social_cards frontend/dist`
after the snapshot export, Vite build and no-JavaScript prerender. It creates
real crawlable paths under `/views/` for the composite board, every bounded
world-markets selector, the finite registered money-market packs and the
headline series present in the sealed snapshot. Generic cards and charts on
every other finite public tab inherit a tab-specific `/views/tabs/<tab>/`
fallback; exact series, market and selector routes declared closer to the
shared data take precedence. Each view receives a unique, content-addressed
1200x630 PNG and complete Open Graph/Twitter metadata. The same pass upgrades
the root, market aliases, daily dispatches and articles.

This is deliberately a publish-time projection. It reads only the sealed
`data/overview.json` and the reviewed money-market coverage receipt; it never
collects data, opens the canonical observation store, or fits a model while a
card is generated or read. Missing, stale, restricted and source-fault states
remain visible and never become zero or calm. The aggregate board labels its
clock `SNAPSHOT GENERATED`; it does not relabel a fresh rebuild as the oldest
component's evidence clock. Individual series and world-market projections
keep their own evidence-as-of clock when the sealed payload supplies one.

Frontend share actions use the same owned paths: dispatches resolve to their
clean detail URL, registered money markets to the selected market ID, exact
headline readings to `/views/series/<id>/`, and bounded world-market charts to
their matching selector. Multi-series analyses use the owning tab's sealed
summary instead of a fabricated single-series reading. The generated manifest
keeps `share_route_contract.fragment_only_gaps` empty, and the frontend route
test proves no exposed public share action hands an unfurler a `/#...` URL.

Five surfaces deliberately expose no share action. CORPUS is an unbounded,
rights-aware remote registry; TIME MACHINE is an arbitrary request-time replay
rather than a sealed publication input; ACCOUNT contains private viewer and
credential state. WORKBENCH contains arbitrary provider, pair and history selections.
GIFT CITY contains caller-supplied gold inventory and financing assumptions.
Their reasons are recorded under
`share_route_contract.non_shareable_surfaces`. Article detail pages already
carry unique cards; the article archive remains an archive-level page, not a
fabricated article selection.

Pillow is not part of the signed Seiche package identity. Static and full-suite
CI lanes install the reviewed CPython 3.12 Linux wheel from
`ops/requirements-social-cards.txt` with `--only-binary=:all:` and
`--require-hashes` before collecting the card tests or invoking the renderer.
This keeps the image toolchain outside `backend/pyproject.toml`; the package
metadata carries version `0.16.2`. The image dependencies remain hash-pinned
separately from the package metadata.

The shared corpus is an explicit gap in the finite publisher. Dataset IDs are
unbounded and the corpus lives behind a separate rights-aware service, so
Seiche does not eagerly copy or pre-render every dataset receipt. Any future
on-demand corpus card endpoint must be cache-only and must preserve status,
license review, evidence class, event/knowledge clocks, `restricted`,
`unavailable`, stale state and `download: null`. The generated
`/share/cards/manifest.json` records this boundary for deploy verification.

## Release prerequisites

For a compatible frontend-only change, use the separately signed
[frontend publication contract](FRONTEND-PUBLICATION.md). Its receipt identifies
the exact UI source while the existing backend/corpus receipts keep their actual
subjects and all live validation requirements. The application release procedure
below remains required for runtime, package, catalog or data-contract changes.

1. **Pin the release signer outside the release commit.** Configure the
   repository variable `RELEASE_SIGNING_KEY_FINGERPRINT` to the sole reviewed
   key fingerprint before running any publisher:
   ```bash
   expected="$(ssh-keygen -E sha256 -lf ops/deploy/release-allowed-signers | awk '{print $2}')"
   test "$expected" = "SHA256:yhoa/PIDMM6M/ZennILp8jtRJy5pArncJRARbQssTMI"
   gh variable set RELEASE_SIGNING_KEY_FINGERPRINT \
     --repo beepboop2025/seiche --body "$expected"
   ```
   The file inside the tag supplies Git's allowed-signers syntax; the GitHub
   variable is the independent trust root that prevents a candidate commit
   from approving its own replacement key.

2. **Deploy the exact signed commit.** After Railway has accepted production
   authority, follow the [application update runbook](../ops/deploy/RAILWAY-APPLICATION-UPDATES.md).
   Fast-forward the reviewed SSH-signed release commit to `main`, preserve the
   current data, and require the signed successor activation and its fresh
   recovery/off-site proof. Public health must report the actual application SHA
   and Railway deployment. Keep the old Hetzner poller, deploy workflow and writers
   disabled; they cannot resume after Railway activation. Confirm the production
   MCP endpoint only after these deployment and data-readiness proofs pass:
   ```bash
   curl -sX POST https://api.seiche.info/mcp -H 'content-type: application/json' \
     -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}'
   ```

   After the exact commit is live and the catalog's corpus receipt values have
   been verified against that deployment, create the catalog-declared receipt
   tag on that exact commit. This receipt is independent of the corpus version
   tag: it binds the current catalog bytes and live release evidence to the
   workflow SHA. The `r32` receipt does not change corpus version
   `1.0.0`, its release ID, baseline counts or content hashes. Current BIS counts
   require the separate verified materialization proof. Never move or reuse an
   existing receipt tag.
   Keep the previous `r31` receipt on its original 0.16.1 source; `r32` binds
   this 0.16.2 application source to the same independently versioned corpus.
   ```bash
   release_sha="$(git rev-parse HEAD)"
   test "$release_sha" = "$(git rev-parse origin/main)"
   receipt_tag=market-corpus-receipt-corpus-7cb1695c6affa707-r32
   test "$(jq -r '.entries[] | select(.identifier == "urn:air:seiche.info:mcp:market-corpus") | .metadata.publicationReceipt | fromjson | .tag' frontend/public/.well-known/ai-catalog.json)" = "$receipt_tag"
   ! git rev-parse --verify --quiet "refs/tags/$receipt_tag"
   ! git ls-remote --exit-code --tags origin "refs/tags/$receipt_tag"
   git tag -s -m "Seiche exact-SHA market corpus receipt r32" \
     "$receipt_tag" "$release_sha"
   git -c gpg.format=ssh \
     -c gpg.ssh.allowedSignersFile=ops/deploy/release-allowed-signers \
     verify-tag "$receipt_tag"
   test "$(git rev-list -n 1 "$receipt_tag")" = "$release_sha"
   git push origin "refs/tags/$receipt_tag"
   ```

3. **Create and push the annotated SSH-signed version tag.** A tag push starts
   `publish-pypi.yml`. Four separate runners enforce the boundary: an
   unprivileged build produces reproducible candidates; an independent verifier
   re-authenticates the tag, main ancestry, and external signer fingerprint and
   compares the candidates with a third pristine Git archive; a permissionless
   smoke runner executes only a disposable download; and the environment-gated
   OIDC runner downloads a fresh copy of the immutable verified artifact,
   rechecks canonical names and hashes without importing package code, and
   publishes it. Package execution therefore cannot mutate the published copy.
   Recovery dispatch is bound to that same immutable tag:
   ```bash
   gh workflow run publish-pypi.yml \
     --repo beepboop2025/seiche \
     --ref v0.16.2 \
     -f release_tag=v0.16.2
   ```
   Do not run a local token-backed `twine upload`: PyPI versions are immutable,
   and bypassing the signed-tag/OIDC gate would sever the artifact-to-commit
   receipt. Restore the trusted workflow instead.

   Seiche keeps the package version identical across `backend/pyproject.toml`,
   `server.json`, runtime discovery, and the AI catalog. Publish that exact
   package before the immutable MCP Registry entry; do not advertise a package
   version that PyPI cannot resolve.
   The `mcp-name: io.github.beepboop2025/seiche` line in `backend/README.md`
   ships in the package description — that's how the registry proves you own it.

4. **Wait for the immutable PyPI receipt.** Do not create the GitHub Release
   while the tag-triggered PyPI workflow is queued or failing. Watch that run to
   completion, then confirm PyPI exposes exactly one wheel and one source archive
   for `0.16.2` and retain their server-reported SHA-256 digests:
   ```bash
   gh run list --repo beepboop2025/seiche \
     --workflow publish-pypi.yml --event push --limit 10
   gh run watch RUN_ID --repo beepboop2025/seiche --exit-status
   curl --fail --show-error --silent \
     https://pypi.org/pypi/seiche/0.16.2/json |
     jq -r '.urls[] | [.filename, .digests.sha256] | @tsv'
   ```
   The workflow already verifies the immutable PyPI bytes against the signed
   tag. The owner receipt records the successful run URL, filenames, and both
   digests; a merely existing project page is insufficient.

   The `publish-static` and full `publish` workflows deliberately stop before
   their first public write while a release is staged on `main`. Their shared
   `verify_catalog_publication.py` gate requires the externally pinned signer,
   an annotated signed tag whose release-identity files match the checkout,
   both exact PyPI bodies and SHA-256 receipts, a fault-free hosted runtime on
   the same version, and matching public MCP discovery. After the runtime and
   PyPI receipts are green, rerun the original exact-SHA static jobs; never
   bypass this gate to advertise a package version that does not yet exist.

   Once that release is published, daily and weekly desk commits can publish
   with its existing corpus receipt. The fallback requires the receipt tag to
   target the independently verified signed `v{version}` release. Every commit
   from that release to the workflow SHA must have one parent, author
   `desk@seiche.info`, and a subject beginning `dispatch: ` or `week ahead: `.
   Each commit must change at least one regular, nonexecutable (`100644`)
   generated file, confined to these direct-child paths:

   - `frontend/public/dispatches/*.md` and `*.json`;
   - `frontend/public/articles/*.md` and `*.json`, including `learning.json`;
   - `backend/seiche/dispatches/*.desk.md`, `state.json`, `weekly_state.json`,
     and `odds_ledger.jsonl`.

   Nested paths, source files, release metadata, workflows, executable files,
   symlinks, gitlinks, empty commits, and merges refuse this fallback. Git
   changes are checked per commit with rename detection disabled, so reverting
   an intervening code or catalog edit does not restore eligibility. A fresh
   signed corpus receipt on the exact workflow SHA retains its existing
   independent-release path; none of these rules permit moving an old tag.

5. **Confirm the Zenodo GitHub integration is enabled before releasing.** Sign
   in at <https://zenodo.org/account/settings/github/>, synchronize repositories,
   and verify that `beepboop2025/seiche` is toggled **On**. Zenodo archives new
   GitHub releases only after repository enablement. The repository's
   [`.zenodo.json` follows Zenodo's documented GitHub authoring format](https://help.zenodo.org/docs/github/describe-software/zenodo-json/) and
   explicitly carries version `0.16.2`, language `eng`, `upload_type`, license,
   access, creators, related identifiers, and the research boundary. Because
   Zenodo ignores `CITATION.cff` whenever `.zenodo.json` is present, all required
   release metadata must remain complete in this file. CI pins and checks the
   current Zenodo-RDM GitHub adapter that translates these legacy authoring
   fields into an RDM deposit; the old internal `legacyrecord.json` deposit
   schema is not the raw `.zenodo.json` authoring contract.
   Confirm that no release exists yet:
   ```bash
   if gh release view v0.16.2 --repo beepboop2025/seiche >/dev/null 2>&1; then
     echo "v0.16.2 already released; inspect receipts instead of recreating it" >&2
     exit 1
   fi
   ```

6. **Create one GitHub Release from the verified tag.** This is the event that
   starts Zenodo archival plus the MCP and GHCR publishers. It must happen only
   after steps 4 and 5 are green:
   ```bash
   gh release create v0.16.2 \
     --repo beepboop2025/seiche \
     --verify-tag \
     --title "Seiche 0.16.2" \
     --generate-notes
   ```
   Do not delete and recreate the release as a retry mechanism. Use the
   tag-bound workflow recovery commands below so every receipt retains one
   release identity.

7. **Receipt the three release-triggered surfaces.** Treat these as separate
   outcomes even though the GitHub Release starts them concurrently:

   - **Zenodo:** wait for the integration to archive `v0.16.2`; open the record,
     confirm version `0.16.2`, software type, open access, creator, license, and
     GitHub relationship, then record the version DOI, concept DOI, record URL,
     and archive checksum. Do not claim a DOI while only `.zenodo.json` exists.
   - **MCP Registry:** watch `publish-mcp.yml`, then query the owner namespace and
     retain the workflow URL plus the returned `0.16.2` record. Recovery must use
     the tag as both workflow ref and explicit input:
     ```bash
     gh workflow run publish-mcp.yml --repo beepboop2025/seiche \
       --ref v0.16.2 -f release_tag=v0.16.2
     curl --fail --show-error --silent \
       'https://registry.modelcontextprotocol.io/v0.1/servers/io.github.beepboop2025%2Fseiche/versions/latest'
     ```
   - **GHCR:** the first package version is private by default. Change
     `ghcr.io/beepboop2025/seiche` to **Public**, then rerun only the failed
     `prove-public` job in the original exact-tag workflow run. Do not dispatch
     another build or repeat publication and attestations:
     ```bash
     gh run rerun WORKFLOW_RUN_ID --repo beepboop2025/seiche --failed
     anonymous_config="$(mktemp -d)"
     for platform in linux/amd64 linux/arm64; do
       DOCKER_CONFIG="$anonymous_config" docker pull --platform "$platform" \
         ghcr.io/beepboop2025/seiche@sha256:INDEX_DIGEST
     done
     ```
     The workflow itself anonymously verifies the root provenance and both
     child-manifest CycloneDX attestations from GHCR with exact signer-workflow,
     source-ref, and source-digest constraints. Retain the index and child
     digests, all three attestation results, successful workflow URL, and both
     anonymous digest-pull results. An authenticated owner pull is not a public
     availability receipt. `publish-container.yml` must remain the exclusive
     package writer because GHCR has no atomic compare-and-swap update for tags.

   Add only durable public URLs and immutable identities to
   `distribution/submissions.csv`; keep a surface `prepared` or `pending` until
   its own checks above pass.

8. **Verify the independently published OpenBB extension.** Retain version `0.1.1`
   at its actual source `0778835d7c80f53c4d7c8382b857457b3599dc58` and
   [original run 36827559688](https://github.com/beepboop2025/seiche/actions/runs/36827559688).
   Recheck its original evidence and current public bytes; require the new
   `integrations/openbb` tree to match that source exactly. Do not republish or
   relabel OpenBB for `v0.16.2`.
   The following is the historical `0.1.0` publication procedure from `v0.12.1`
   ([original receipt](https://github.com/beepboop2025/seiche/actions/runs/33942222780));
   it does not select this release's package identity. A future OpenBB update
   requires its own new version. Configure the PyPI pending or
   trusted publisher for project `openbb-seiche`, workflow
   `publish-openbb.yml`, and environment `pypi-openbb`. Invoke the workflow
   explicitly with both independently versioned identities. Its unprivileged
   build job owns the version gate, per-version concurrency lock, exact PyPI
   existence preflight, and reproducibility proof. Independent verification,
   permissionless smoke execution, and minimal OIDC publication then use the
   same four-runner boundary as the main package:
   ```bash
   gh workflow run publish-openbb.yml \
     --repo beepboop2025/seiche \
     --ref v0.12.1 \
     -f release_tag=v0.12.1 \
     -f openbb_version=0.1.0
   ```
   After the immutable PyPI page and clean-install receipt are public, use
   [`integrations/openbb/SUBMISSION.md`](../integrations/openbb/SUBMISSION.md)
   to open the prepared ecosystem-list pull request against
   `OpenBB-finance/awesome-openbb`. Do not describe the extension as
   OpenBB-listed until that pull request is merged and its public README entry
   is independently verified; a merge is not an OpenBB endorsement.

## 1. Official MCP registry (registry.modelcontextprotocol.io)

This is Seiche's primary owner-published namespace. Many downstream catalogues
ingest it, while curated and direct-submission directories retain their own
review and ownership state.

```bash
# install the publisher CLI
brew install mcp-publisher            # or the prebuilt binary from the registry releases

# validate the manifest without publishing
curl --fail --show-error --silent \
  -H 'content-type: application/json' \
  --data-binary @server.json \
  https://registry.modelcontextprotocol.io/v0.1/validate

# authenticate to the io.github.beepboop2025/* namespace (opens a browser)
mcp-publisher login github

# publish
mcp-publisher publish
```

`server.json` already declares both a **PyPI package** (stdio) and the **remote
HTTP endpoint**. If the remote entry is rejected for the GitHub namespace, the
alternative is the DNS-verified `info.seiche` namespace (you own seiche.info and
have the Cloudflare API token): add a TXT record and
`mcp-publisher login dns --domain seiche.info …`. See the runbook comments.

The normal path is `.github/workflows/publish-mcp.yml`: a GitHub Release starts
it after PyPI, and its manual dispatch is the only recovery path. Both routes
verify immutable PyPI wheel and sdist bytes against a pristine archive of the
externally authenticated tag. That job transfers only a hash-bound
`server.json`; the environment-gated OIDC job has no source checkout and runs
only the checksum-pinned publisher. The browser-login commands above are an
owner-controlled last resort, not an equivalent receipt.

## 2. Aggregator registries (submit after the official listing)

Most of these pull from the official registry automatically; a few take direct
submissions. Use the dated, receipt-backed
[`distribution/MCP_DIRECTORIES.md`](../distribution/MCP_DIRECTORIES.md) inventory
as the only directory runbook. It records which entries already exist, which
must be claimed or refreshed, and the current reviewed submission mechanism;
do not duplicate that time-sensitive table here.

Add the topics `mcp`, `model-context-protocol`, `mcp-server` to the GitHub repo
so the crawlers find it.

## 3. Client-native distribution

- **Claude Code plugin** — a one-line `claude mcp add` in the README already
  works; a plugin entry makes it one click.
- **ChatGPT / Codex connector** — the remote `https://api.seiche.info/mcp`
  endpoint is the connector URL.

## Operations that still need an owner

1. Land and receipt the exact signed hosted runtime before advertising its version.
2. Push the signed tag, wait for the immutable PyPI receipt, and confirm the
   Zenodo repository toggle before creating the single GitHub Release.
3. Preserve separate Zenodo DOI, MCP Registry, and anonymous GHCR receipts.
4. Use browser OAuth only if the OIDC workflow is unavailable.
5. Submit to any aggregator that does not ingest the official registry.
6. Publish `openbb-seiche` through OIDC and retain both the PyPI receipt and the
   accepted `awesome-openbb` ecosystem-list receipt.
