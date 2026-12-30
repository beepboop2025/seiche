> Current release scope: eight public research tools, beginning with `source_rights_status`. Legacy forecasts and backtests are unavailable, except Funding Pop, served research only with its skill. The dated directory receipts below remain historical and require a fresh directory refresh after deployment.

# Connect Seiche to MCP clients

Seiche has one hosted, anonymous Streamable HTTP endpoint:

```text
https://api.seiche.info/mcp
```

The examples in this directory connect that endpoint directly. They contain no
API key, bearer token, local command, or package-install step. Seiche's public
tools are read-only evidence surfaces: they retain source clocks, citations,
missing-data states, and the research-not-investment-advice boundary.

These are usable client configurations, not vendor endorsements or directory
publication receipts. The receipt-backed status ledger is
[`distribution/submissions.csv`](../../distribution/submissions.csv).

## Install by client

If a destination file already exists, merge only the `seiche` entry; do not
replace the rest of the file.

### Claude Code

Add Seiche for your user account:

```bash
claude mcp add --transport http seiche --scope user https://api.seiche.info/mcp
```

For a project-scoped setup, merge
[`claude-code.mcp.json`](claude-code.mcp.json) into `.mcp.json` at the project
root. Run `claude mcp list`, then use `/mcp` in an interactive session and
confirm that `seiche` is connected. Claude Code asks users to approve a new
project-scoped server.

### Cursor

Merge [`cursor.mcp.json`](cursor.mcp.json) into `.cursor/mcp.json` for one
project or `~/.cursor/mcp.json` for all projects. Open **Customize → MCP** to
enable or inspect the server. Connection diagnostics appear in the **MCP Logs**
output channel.

### Visual Studio Code

Merge [`vscode.mcp.json`](vscode.mcp.json) into `.vscode/mcp.json`. Run
**MCP: List Servers** from the Command Palette to start, stop, restart, or show
output for `seiche`. VS Code uses Streamable HTTP first for `"type": "http"`.

### Gemini CLI

Merge [`gemini.settings.json`](gemini.settings.json) into
`~/.gemini/settings.json` for user scope or `.gemini/settings.json` for project
scope. Run `/mcp` in Gemini CLI to inspect the discovered tools. The example
keeps `trust` false so tool-call confirmations remain enabled.

### Codex

Merge [`codex.config.toml`](codex.config.toml) into `~/.codex/config.toml` or,
for a trusted project, `.codex/config.toml`. Codex CLI and the Codex IDE
extension use this configuration. Run `codex mcp list` or use `/mcp` to inspect
the connection.

ChatGPT does not use local Codex configuration for MCP apps. See
[`openai.md`](openai.md) for the accurate workspace-draft and public-listing
boundaries.

## Compact India evidence reads

Check `tools/list` for the optional `view` and `metric_id` arguments on
`money_market_context` before using these examples. Support depends on the
deployed server version; source changes alone do not establish hosted support.
If those arguments are absent, use the existing `{"section": "india"}` call.
When supported, start with these arguments:

```json
{"section": "india", "view": "summary"}
```

The summary retains coverage, missing series, findings, sources, caveats and
separate daily/monthly curve constraints. Its `metric_catalog` lists the exact
IDs of exposed cards. Freshness counts cover only those cards; a recent desk
`asof` does not mean every observation is current.

Request one complete card using an ID from that catalog:

```json
{"section": "india", "view": "metric", "metric_id": "IN.RBI.POLICY_REPO_WEEKLY"}
```

The card retains rights, observation/publication/knowledge clocks, availability,
freshness and statistical sample limits. Restricted or missing values stay
explicit; an unknown ID returns `selection_status: "not_found"` and no card.
Each call derives the existing desk from bounded canonical observations: compare
its clocks before combining results. The projection adds no new financial
calculations or collection, and does not pin a snapshot.
Omitting `view` (or using `"full"`) preserves the existing complete India response
and the `/api/v2/india-funding` REST contract. `view` and `metric_id` apply only
to `section: "india"`; `metric_id` is accepted only with `view: "metric"`.

For an opt-in external evaluation with explicit activity and retention measures,
use the [agent evaluation guide](../agent-evaluation/README.md).

## Discovery and publication boundary

Rechecked on 28 December 2026:

- The official MCP Registry record is active at version `0.16.21`.
- Glama lists the eight tools that the hosted server answers.
- The Smithery entry answers "Not found". Smithery closed its proxy service on
  31 October 2026.

Rechecked on 11 October 2026:

- The [official MCP Registry record](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.beepboop2025%2Fseiche/versions/latest)
  is active at version `0.16.2`, with the canonical hosted endpoint.
- Smithery had an
  owner-published entry with sixteen tools matching the hosted server.
- [Glama](https://glama.ai/mcp/connectors/io.github.beepboop2025/seiche) is an
  owner-verified, healthy remote connector with sixteen live tool links.
  Its separate repository score entry exists but has not inspected the schema.
- [LobeHub](https://lobehub.com/mcp/beepboop2025-seiche) now publicly shows the
  accepted claim, current version, validation and sixteen tools. Use the hosted
  HTTP option; outdated autogenerated local alternatives are tracked separately.
- The existing [mcp.so entry](https://mcp.so/servers/seiche) is claimed and its
  overview updated. Its nine-tool cache still needs directory refresh.

The older [Lulu MCPs](https://getlulu.dev/mcps/seiche) observation says indexed, not
owner-claimed; it has not been rechecked by this update. Other mirrors retain
their own observation dates in the [directory inventory](../../distribution/MCP_DIRECTORIES.md).

The `openbb-seiche` 0.1.1 Python package is public. The OpenBB ecosystem PR is
archived/unmerged and the separate official Marketplace application is submitted
with review and fee waiver pending. Other publication routes retain their own
receipt states in the ledger.

Smithery's current flow republishes or scans an anonymous Streamable HTTP URL.
It does not use the obsolete `smithery.yaml` repository descriptor. A static
`/.well-known/mcp/server-card.json` is only a fallback when automatic scanning
fails, and it must be served from the MCP origin (`api.seiche.info`), not merely
committed under an unrelated web root. The existing entry is evidence of
listing, not Smithery verification or official status.

The AI Catalog's ARD entry embeds the official MCP Registry `server.json`
shape and labels that profile explicitly. It is not a claim of conformance to
the separate experimental MCP Server Card extension, whose schema and
recommended discovery path are still changing.

## Current format references

- [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp)
- [Cursor MCP documentation](https://cursor.com/docs/mcp)
- [VS Code MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)
- [Gemini CLI MCP documentation](https://geminicli.com/docs/tools/mcp-server/)
- [Codex MCP documentation](https://developers.openai.com/codex/extend/mcp)
- [OpenAI developer mode and MCP apps](https://help.openai.com/en/articles/12584461-developer-mode-and-full-mcp-connectors-in-chatgpt)
- [Smithery publishing documentation](https://smithery.ai/docs/build/publish)
