# Seiche: funding and FX evidence for Python and AI agents

Research US-dollar funding, money markets, foreign exchange and capital-market
context with source dates, provenance, coverage and known gaps attached. Seiche
is free for everyone.

[Open the terminal](https://seiche.info/) ·
[Connect an agent](https://seiche.info/developers) ·
[Read dated research answers](https://seiche.info/questions/)

This package is a small client of the hosted service at
`https://api.seiche.info/mcp`. It has no dependencies, holds no engine and
computes nothing on your computer: it passes your question on and hands back the
answer unchanged. Seiche does not execute trades and gives no real-time quotes
or investment advice.

## Connect an AI agent

The shortest way needs no installation. Give your agent this address:

```json
{
  "mcpServers": {
    "seiche": {
      "url": "https://api.seiche.info/mcp"
    }
  }
}
```

For agents that start a program on your computer, use the package:

```json
{
  "mcpServers": {
    "seiche": {
      "command": "uvx",
      "args": ["--from", "seiche", "seiche-mcp"]
    }
  }
}
```

`seiche mcp`, `seiche-mcp` and `python -m seiche.mcp_server` all start the same
thing, so settings written for earlier versions keep working.

## Ask from the command line

```bash
python3 -m pip install --upgrade seiche
seiche tools
seiche call money_market_context '{"section": "summary"}'
seiche call money_market_context '{"section": "countries", "country": "JP"}'
seiche research --topic funding
```

| Research task | Tool and arguments |
| --- | --- |
| See what may be shown and what is withheld | `source_rights_status` |
| Get compact USD funding evidence | `money_market_context` with `{"section": "summary"}` |
| Review a country's funding references | `money_market_context` with `{"section": "countries", "country": "JP"}` |
| Check source freshness and faults | `data_health` |
| Discover connected evidence products | `research_network` |

No account and no key are needed. The service has a daily allowance for each
network address; when it is used up the answer says so and names the time it
starts again. Keep the returned dates, coverage, caveats and unavailable states
in your work. A successful request does not make every source current.

## What changed with 0.16.23

Earlier versions of this package ran the engine on your computer. It is developed
privately since 30 December 2026 and runs at seiche.info. Two things follow:

- Your questions go to `api.seiche.info` instead of being answered on your computer.
- Commands that ran the engine, such as `seiche pull`, `seiche brief` and
  `seiche serve`, now end with a note that says where to go.

## Connect the product family

| Need | Product |
| --- | --- |
| Bank disclosures and named-institution evidence | [LiquiLens](https://liquilens.in/) |
| Indicative BTC exit cost and market-depth research | [Undertow](https://liquilens-undertow.com/) |
| China and regional public-record research | [Palimpsest](https://palimpsest.info/) |

The canonical registry ownership marker is:

```text
mcp-name: io.github.beepboop2025/seiche
```

## Licence and data

The files of this package are under AGPL-3.0-or-later. That licence covers
neither the hosted service and its engine nor data from other publishers: every
source keeps its own terms, and the answers name them. Review the source
citation and rights fields before you publish data again.
