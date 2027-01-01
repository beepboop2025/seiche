# Seiche as an agent tool (MCP)

Seiche speaks the [Model Context Protocol](https://modelcontextprotocol.io). An agent can ask
it for dated records of the money market: what overnight cash costs and where it sits, what a
currency pair did, and which publisher each figure comes from. Every answer keeps the day of
its figures, their sources and what is missing.

## Connect

The hosted server needs no installation, no account and no key:

```sh
claude mcp add --transport http seiche https://api.seiche.info/mcp
```

Settings for Cursor, VS Code, Gemini CLI and Codex are in
[`integrations/mcp-clients`](../integrations/mcp-clients/).

For an agent that starts a program on your computer, use the package
[`seiche`](https://pypi.org/project/seiche/). It hands each question to the hosted server and
returns the answer unchanged:

```json
{
  "mcpServers": {
    "seiche": {"command": "uvx", "args": ["--from", "seiche", "seiche-mcp"]}
  }
}
```

## The eight public tools

| Tool | What it answers |
| --- | --- |
| `source_rights_status` | What may be shown, what is withheld, and why. Start here. |
| `data_health` | The clock and the faults of every source |
| `money_market_context` | US dollar funding, the India desk and 34 country profiles, by `section` |
| `world_markets_context` | Money markets, currencies, capital markets and China coverage in one summary |
| `market_workbench` | Dated currency histories and accepted annual China series |
| `gift_city_context` | Dated evidence on GIFT City and the India and UAE corridor |
| `gold_inventory_carry` | What a gold inventory costs to finance, from your own inputs |
| `research_network` | Datasets, their rights, and the next tool in the product family |

The [tool selection guide](MCP-TOOL-ROUTING.md) says which one to ask first. No tool gives a
forecast, a score, a comparison with past days or a replay in this release: the terms of some
sources do not clearly allow a public copy of what those tools rest on.

The same readings are served over plain HTTP. `https://api.seiche.info/api` lists the open
routes and names the withheld ones, and [the developer page](https://seiche.info/developers)
has examples.

## Allowance

Seiche is free: there is no paid tier and no upgrade. The daily allowance only keeps the
shared server responsive. An address without an account has 200 tool calls a day (UTC) and 60
a minute; listing the tools is not counted. `GET https://api.seiche.info/mcp/usage` shows what
is left. If you need more for research, write to [desk@seiche.info](mailto:desk@seiche.info).

## What to keep in your work

Keep the returned dates, units, coverage, rights and unavailable states. A partial or missing
reading is a gap; it never means calm. Seiche is research, not investment advice, and executes
no trades.
