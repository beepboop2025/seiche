#!/usr/bin/env python3
"""Take the family's shared explore modules from a liquilens-site checkout.

    python3 scripts/sync_explore.py --from ../liquilens-site
    python3 scripts/sync_explore.py --check

The drawing tools (the object graph, the square board, the date line, the map beside a text, tables you can work
with, the bar of a page's parts) are written once, in liquilens-site `research-ui/explore/`, and copied here byte for
byte apart from two things: the files end in `.js`, as every script of this site does, and only the drawings' part of
the stylesheet comes along. What Seiche draws with them is its own: `main.js`, `strips.js`, `rates.js`, `dollars.js`,
`markets.js`, `india.js`, `fx.js`, `curves.js`, `ask.js`, `days.js`, `find.js`, `links.js` and `pages.css`.
`funding-days.js` is made from `frontend/src/fundingDays.ts` by `frontend/scripts/explore-days.mjs`.

`--check` needs no other checkout. It proves that nobody edited a copy by hand; the fix belongs in liquilens-site.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERE = ROOT / "frontend" / "public" / "research-ui" / "explore"
RECORD = ROOT / "scripts" / "explore_shared.json"
MODULES = ("board", "clock", "dom", "graph", "rail", "tables", "tabs")
NOTE = "Shared with liquilens.in: change it there, then run scripts/sync_explore.py."


def module(text: str) -> str:
    text = re.sub(r'(from\s+"\./[a-z]+)\.mjs"', r'\1.js"', text)
    if ".mjs" in text:
        raise SystemExit("a shared module still names an .mjs file")
    return f"// {NOTE}\n{text}"


def drawings(css: str) -> str:
    """The variables and the drawings, without the other site's page styles and reserved heights."""
    top = re.search(r"html\[data-explore\] \{\n.*?\n\}\n", css, re.S)
    start = css.index("/* ---------------------------------------------------------------- 2. the drawings */")
    room, rest = css.index("/* room kept for each drawing"), css.index("@media (max-width: 1079px) { .x-graph {")
    if not top or not start < room < rest:
        raise SystemExit("the shared stylesheet changed its parts; look at drawings()")
    return f"/* {NOTE} */\n{top.group(0)}\n{css[start:room]}{css[rest:]}"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="source", type=pathlib.Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        record = json.loads(RECORD.read_text())
        wrong = [name for name, value in record.items() if digest((HERE / name).read_text()) != value]
        for name in wrong:
            print(f"frontend/public/research-ui/explore/{name} is not the shared copy", file=sys.stderr)
        return 1 if wrong else 0
    if not args.source:
        parser.error("say where the liquilens-site checkout is: --from <folder>")
    shared = args.source / "research-ui" / "explore"
    made = {f"{name}.js": module((shared / f"{name}.mjs").read_text()) for name in MODULES}
    made["explore.css"] = drawings((shared / "explore.css").read_text())
    HERE.mkdir(parents=True, exist_ok=True)
    for name, text in made.items():
        (HERE / name).write_text(text)
    RECORD.write_text(json.dumps({name: digest(text) for name, text in sorted(made.items())}, indent=2) + "\n")
    print(f"{len(made)} shared files taken from {args.source}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
