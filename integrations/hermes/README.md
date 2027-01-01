# Seiche for Hermes

A small kit that turns [hermes-agent](https://github.com/NousResearch/hermes-agent) into a desk
agent for US dollar funding, money markets and reference currencies. It answers in your chat
from the public tools of Seiche, with the date and the publisher of every figure. Seiche is
free: the kit needs no account and no key for it.

| Path | What it is |
| --- | --- |
| [`skills/seiche-desk-brief`](skills/seiche-desk-brief/SKILL.md) | A short note on dollar funding: what it costs, what moved, what speaks against it, what is missing |
| [`skills/seiche-data-watch`](skills/seiche-data-watch/SKILL.md) | A watch that speaks only when a source fails or a new figure crosses a line you set |
| [`skills/seiche-world-markets`](skills/seiche-world-markets/SKILL.md) | Money markets and currencies of other countries, each with its own clock |
| [`AGENTS.md`](AGENTS.md) | The rules of the desk agent and the list of its tools |
| [`config.example.yaml`](config.example.yaml), [`env.example`](env.example) | Settings to merge into your own |
| [`BOOTSTRAP.md`](BOOTSTRAP.md) | The first message to send: the agent checks its own connection |
| [`install.sh`](install.sh) | Copies the skills and the rules into `~/.hermes` and prints the steps left to you |

## Start

Install [hermes-agent](https://github.com/NousResearch/hermes-agent) as its own guide says. Then:

```sh
./install.sh              # or ./install.sh --hermes-home /path/to/home
hermes tools              # after merging config.example.yaml: the eight Seiche tools appear
hermes gateway
```

Send the message in [`BOOTSTRAP.md`](BOOTSTRAP.md) to your bot. Scheduled notes are up to you:
ask the agent for a brief at the hour you want.

## The eight tools

`source_rights_status`, `data_health`, `money_market_context`, `world_markets_context`,
`market_workbench`, `gift_city_context`, `gold_inventory_carry` and `research_network`. The
[guide to the tools](../../docs/MCP.md) has the details. An address without an account has 200
calls a day (UTC); a brief takes two to four.

Research, not investment advice. The agent places no orders and gives no forecast.
