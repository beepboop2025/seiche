---
name: seiche-data-watch
description: Watch the sources of Seiche and a few figures the operator named, and speak only when something happened. Use in a scheduled job, for "tell me if", or for "is the data fresh".
version: 2.0.0
license: AGPL-3.0-or-later
metadata:
  hermes:
    tags: [seiche, finance, alerts, data-quality]
    related_skills: [seiche-desk-brief]
---

# Seiche data watch

A message about nothing teaches people to ignore the one that matters. Most passes end in
silence, and that is a good pass.

## One pass

1. Call `data_health` with `{}`. Note the faults and the sources that are not fresh.
2. If the operator set lines for figures, call `money_market_context` with the section that holds
   them, and note value, unit and day of each.
3. Compare with the state of the last pass. With none on file, store this one and say nothing.
4. If something below happened, send one message for everything together. Then store the new
   state.

## What counts

- A source that fails now and did not before, or one that is back.
- A source that became stale although its publisher's own calendar says that a figure was due. A
  quiet weekend or a monthly series between two months is no event.
- A figure with a NEW day beyond a line the operator set in words, for example "SOFR more than 5
  bp above the Fed's rate on reserves". A line that is still crossed the next day is no news.

## Form

```
Seiche watch, {day and time, UTC}
{one line for each event: what, the value with its unit and day, what it was before}
Source: seiche.info. Research, not investment advice.
```

## Limits

- "Daily quota reached" concerns the caller: 200 calls a day, counted from 00:00 UTC. Wait;
  report no outage.
- If the service does not answer at all, try once more after a few minutes, then say exactly that.
- Report; repair nothing.
