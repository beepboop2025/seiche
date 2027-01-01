---
name: seiche-desk-brief
description: Write a short, dated note on US dollar funding from the public tools of Seiche. Use for a morning note, for "what is funding doing", or when a scheduled brief is due.
version: 2.0.0
license: AGPL-3.0-or-later
metadata:
  hermes:
    tags: [seiche, finance, funding, brief]
    related_skills: [seiche-data-watch, seiche-world-markets]
---

# Seiche desk brief

A note that fits into a chat: what overnight dollars cost, what moved, what speaks against the
first impression, and what is missing. Every number comes from a call made for this note.

## Calls

1. `data_health` with `{}`. A source at fault, or later than its own calendar allows, belongs in
   the note.
2. `money_market_context` with `{"section": "summary"}`. It returns the strongest signal, the
   countercase, the coverage and the day of the desk.
3. One more section if the question needs it: `policy_corridor`, `secured_distributions`,
   `repo_segments`, `unsecured_funding`, `bills_cash_curve`, `liquidity_buffers` or
   `mmf_plumbing`. Each card gives a value, its unit, its day and its change.
4. If a reader asks for a currency: `market_workbench` with
   `{"provider": "ecb", "base": "EUR", "quote": "USD", "days": 90}`.

## Form

```
US dollar funding, {day of the desk}

Overnight: SOFR {value}% ({day}), {n} bp {above or below} the Fed's rate on reserves
Stands out: {the strongest signal, with its value and its day}
Against it: {the countercase, with its value and its day}
Changed since the last note: {only figures with a new day, or "nothing new"}
Missing or late: {names, or "nothing"}

Source: seiche.info, from the publishers named there. Research, not investment advice.
```

## Rules

- A percentile says how unusual a figure is against its own last three years. It is no chance of
  an event; never turn it into one.
- If a source is late or at fault, say so before any figure that rests on it.
- On a dull day one line is a complete note.
