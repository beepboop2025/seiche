# Country funding and sovereign references

Seiche's country desk covers 34 countries beside its US dollar and India desks, with policy
rates, interbank references and government yields from official publishers. Each figure keeps
its publisher, its date and its rhythm; a country without a daily curve says so.

```text
GET https://api.seiche.info/api/v2/country-funding
GET https://api.seiche.info/api/v2/country-funding/JP
```

As an agent tool, ask `money_market_context` with `{"section": "countries"}` for the list and
with `{"section": "countries", "country": "JP"}` for one country. On the website, open
[Money markets](https://seiche.info/money-markets/).

Monthly references and daily curves have different definitions, and euro-area countries share
one policy rate. Coverage is not proof of a complete market, and a missing series is an
answer, not a reason to invent a benchmark.
