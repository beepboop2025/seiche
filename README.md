# Seiche

Free on Telegram: [US dollar funding, a card a day and every change of state](https://t.me/USFundingStress) · On X: [@undertow_seiche](https://x.com/undertow_seiche) · [All our accounts](https://liquilens.in/telegram/)

**Seiche is a free public research service on US dollar funding, money markets, foreign
exchange and the capital markets behind them.** Every reading keeps its source, its date,
its unit and its gaps. Open it at [seiche.info](https://seiche.info/), connect an AI agent,
or take one of the clients in this repository. There is no paywall, and the public tools
need no account and no key.

> A **seiche** is a standing wave in an enclosed body of water, invisible from the
> shore, until it sloshes over the edge. Funding stress behaves the same way.

## Connect and ask one question

Hosted Streamable HTTP MCP; no local server or API key for the public read-only tools.
Add the products you need to Claude Code:

```sh
claude mcp add --transport http seiche https://api.seiche.info/mcp
claude mcp add --transport http liquilens https://api.liquilens.in/mcp
claude mcp add --transport http undertow https://api.seiche.info/undertow/mcp
```

**Try this first:** Which US money-market funding channel looks most stretched against its own last three years, and what is the countercase? Give the date of every source, and say what is missing.

[Try it in your browser](https://liquilens.in/start/?task=funding) ·
[Settings for Cursor, VS Code, Gemini CLI and Codex](integrations/mcp-clients/) ·
[Free three-product starter kit and skill](https://liquilens.in/agents/#connect)

| Needed output | Tool | First arguments |
| --- | --- | --- |
| Cross-market summary and coverage gaps | `world_markets_context` | `{"section":"summary"}` |
| Detailed rates, spreads and funding-desk evidence | `money_market_context` | `{"section":"summary"}` |
| Dated FX observations and accepted China annual histories | `market_workbench` | `{"provider":"h10","base":"USD","quote":"CNY","days":365}` |
| Dataset catalog and links to sibling-product tools | `research_network` | `{"topic":"institutions","offset":0,"limit":12}` |
| What may be shown, and what is withheld | `source_rights_status` | `{}` |
| The clock and the faults of every source | `data_health` | `{}` |
| Dated evidence on GIFT City and the India and UAE corridor | `gift_city_context` | `{}` |
| What a gold inventory costs to finance, from your own inputs | `gold_inventory_carry` | see its input schema |

The [guide to the tools](docs/MCP.md) and the [tool selection guide](docs/MCP-TOOL-ROUTING.md)
have examples for every tool.

## What is in this repository

| Folder | What it is |
| --- | --- |
| [`clients/pypi`](clients/pypi/) | The package [`seiche`](https://pypi.org/project/seiche/), from version 0.16.23 on: a command line and a local MCP server that hand your question to the hosted service and return its answer unchanged |
| [`clients/python`](clients/python/), [`clients/javascript`](clients/javascript/), [`clients/r`](clients/r/) | Clients of the world-markets API without dependencies |
| [`integrations/openbb`](integrations/openbb/) | Provider and router for OpenBB, published as [`openbb-seiche`](https://pypi.org/project/openbb-seiche/) |
| [`integrations/mcp-clients`](integrations/mcp-clients/) | Ready settings for Claude Code, Cursor, VS Code, Gemini CLI and Codex |
| [`integrations/hermes`](integrations/hermes/) | A kit for a desk agent that reads Seiche |
| [`integrations/datacommons`](integrations/datacommons/) | 11,163 observations of the Office of Financial Research in 10 series, with their rights review |
| [`distribution/datasets`](distribution/datasets/) | Metadata for these data files: Croissant, Frictionless, DCAT, RO-Crate, Hugging Face and Kaggle |
| [`notebooks`](notebooks/) | Compare historical US repo rates and money market fund holdings, [also in Google Colab](https://colab.research.google.com/github/beepboop2025/seiche/blob/main/notebooks/seiche_direct_ofr_research.ipynb) |

## The engine

The engine that collects the sources and computes the readings is developed privately
since 30 December 2026. Seiche itself stays free for everyone: the website, the API, the MCP
tools and the Telegram channel. The [methodology](https://seiche.info/methodology) describes
how each reading is made, and the [page for sceptics](https://seiche.info/skeptic) says what
you can check without us.

## Limits

Seiche is research, not investment advice. It is no real-time quote service and executes
no trades. A missing or withheld figure is named as missing; it is never filled in and never
means calm. Data keep the terms of their publishers, and every answer names them.

## The lab

LiquiLens, Seiche and Undertow are connected research products of **LIQUILENS PRIVATE
LIMITED**, a registered company in India. **Seiche** reads the plumbing,
**[LiquiLens](https://liquilens.in/)** organizes institution evidence for review, and
**[Undertow](https://liquilens-undertow.com/)** measures market liquidity.
[Company profile](https://liquilens.in/company-profile.json)

## Help

- A wrong or stale figure, a bug or a wish: [open an issue](https://github.com/beepboop2025/seiche/issues/new/choose).
- A security problem: [report it privately](https://github.com/beepboop2025/seiche/security/advisories/new).
- Anything else: [desk@seiche.info](mailto:desk@seiche.info).

To cite Seiche, use [CITATION.cff](CITATION.cff).

## Licence

The files in this repository are under [AGPL-3.0-or-later](LICENSE), unless a file names
another licence. That covers neither the hosted service and its engine nor data from other
publishers.

<!-- mcp-name: io.github.beepboop2025/seiche -->
