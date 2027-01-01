"""seiche: ask the free hosted evidence service from the command line.

  seiche tools                     list the tools with one line each
  seiche call NAME [JSON]          call a tool and print its answer
  seiche research [--topic TOPIC]  read connected public evidence
  seiche mcp                       serve the tools to an agent on this computer
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .client import Hosted, Unreachable

# Commands of the versions that carried the engine. They stay known so that an
# old script gets a reason and not a riddle.
RETIRED = (
    "alert", "analogs", "ask", "backtest", "bathymetry", "book", "brief", "market-backfill",
    "market-collect", "market-validate", "market-worker", "ml", "navigator", "nbs-intake", "notary",
    "nyfed-history-import", "physics", "pull", "replay", "scenarios", "serve", "source-collect",
    "source-worker", "swell", "user", "watch", "wrecks",
)


def _retired(name: str) -> int:
    print(
        f"seiche {name}: this command ran the engine on your own computer. The engine now runs at\n"
        "https://seiche.info, free for everyone, and this package connects to it.\n"
        "  seiche tools    lists what you can ask it",
        file=sys.stderr,
    )
    return 2


def _print_answer(result: dict) -> int:
    texts = [part.get("text", "") for part in result.get("content", []) if part.get("type") == "text"]
    print("\n".join(texts) if texts else json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result.get("isError") else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in RETIRED:
        return _retired(argv[0])
    parser = argparse.ArgumentParser(
        prog="seiche", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"seiche {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.add_parser("tools")
    call = sub.add_parser("call")
    call.add_argument("name")
    call.add_argument("arguments", nargs="?", default="{}", help="a JSON object")
    research = sub.add_parser("research")
    research.add_argument("--topic", default="all")
    research.add_argument("--offset", type=int, default=0)
    research.add_argument("--limit", type=int, default=12)
    sub.add_parser("mcp")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "mcp":
        from .mcp_server import main as serve

        return serve()
    try:
        hosted = Hosted()
        if args.command == "tools":
            for tool in hosted.ask("tools/list")["tools"]:
                print(f"{tool['name']:<24} {tool.get('title') or tool.get('description', '')}")
            return 0
        if args.command == "research":
            wanted = {"topic": args.topic, "offset": args.offset, "limit": args.limit}
            return _print_answer(hosted.ask("tools/call", {"name": "research_network", "arguments": wanted}))
        try:
            arguments = json.loads(args.arguments)
        except ValueError:
            arguments = None
        if not isinstance(arguments, dict):
            parser.error("the arguments must be one JSON object, for example '{\"section\": \"summary\"}'")
        return _print_answer(hosted.ask("tools/call", {"name": args.name, "arguments": arguments}))
    except Unreachable as error:
        print(f"seiche: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
