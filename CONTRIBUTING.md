# Contributing to Seiche

This repository holds the clients, the integrations, the data files and the notebooks of
Seiche. The engine behind [seiche.info](https://seiche.info/) is developed privately, so a
change to it cannot be sent here. What helps most:

- **A wrong or stale figure.** Use the [data-quality form](https://github.com/beepboop2025/seiche/issues/new/choose)
  and name the page or tool, the figure, its date and the publisher's own value.
- **A bug in a client or an integration.** Describe the smallest case that shows it, or send
  a pull request with a test.
- **A wish.** Say which question you could not answer with Seiche.
- **A security problem.** Never in public: [report it privately](https://github.com/beepboop2025/seiche/security/advisories/new).

## Pull requests

Keep a change small, say what a user sees afterwards, and run the tests of the folder you
touched:

```sh
(cd clients/pypi && python3 -m unittest discover -s tests)
python3 -m pytest clients/python
node --test clients/javascript/world-markets.test.mjs
python3 distribution/datasets/stage.py --validate-only
```

A client never invents a value: it hands on dates, sources, gaps and refusals as the service
gives them. By sending a change you agree that it is published under
[AGPL-3.0-or-later](LICENSE).
