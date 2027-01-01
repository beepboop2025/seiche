---
name: seiche-world-markets
description: Read money markets, policy rates and reference currencies outside the United States from Seiche, each with its own clock and source. Use for a question about one country, or for a round of several.
version: 2.0.0
license: AGPL-3.0-or-later
metadata:
  hermes:
    tags: [seiche, finance, money-markets, currencies]
    related_skills: [seiche-desk-brief]
---

# Seiche world markets

## Calls

1. For a question across markets: `world_markets_context` with `{"section": "summary"}`, then only
   the section you need (`money_markets`, `forex`, `capital_markets` or `china_macro`).
2. For one country: `money_market_context` with `{"section": "countries"}` lists the countries on
   file; with `{"section": "countries", "country": "JP"}` it returns one of them.
3. For India: `money_market_context` with `{"section": "india", "view": "summary"}`, then one
   exact `metric_id` with `"view": "metric"`.
4. For a pair of currencies: `market_workbench` with a provider, a base, a quote and a number of
   days, for example `{"provider": "ecb", "base": "EUR", "quote": "INR", "days": 365}`.
5. For GIFT City and the India and UAE corridor: `gift_city_context` with `{}`.

## Form

One line for each country: the rate, its name, its day and its publisher, then the currency with
its own day. Close with what is missing.

## Rules

- Each country is measured against its own past. "Unusual for India" can be said; "India is more
  stressed than Japan" cannot.
- A monthly reference beside a daily rate is called monthly.
- A country without a figure on file is a gap, not a calm market. For China's own money-market
  rates nothing may be shown; say so and fetch no substitute.
- A reference rate is no price at which somebody can deal.
