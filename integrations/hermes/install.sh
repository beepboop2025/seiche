#!/usr/bin/env bash
# Install the Seiche kit into a Hermes home.
#
#   ./install.sh                            into ~/.hermes
#   ./install.sh --hermes-home /path/to/home
#
# It may be run again: it refreshes its own three skills in place. It never touches your
# config.yaml, your .env or an AGENTS.md that is already there.

set -euo pipefail

kit="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
home="${HOME}/.hermes"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --hermes-home) home="${2:?a path is missing}"; shift 2 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ ! -d "$home" ]]; then
  echo "$home does not exist. Install hermes-agent first: https://github.com/NousResearch/hermes-agent" >&2
  exit 1
fi

target="$home/skills/seiche"
mkdir -p "$target"
for skill in seiche-desk-brief seiche-data-watch seiche-world-markets; do
  rm -rf "${target:?}/$skill"
  cp -R "$kit/skills/$skill" "$target/$skill"
  echo "installed $target/$skill"
done

if [[ -f "$home/AGENTS.md" ]]; then
  echo "kept your own $home/AGENTS.md; the rules of this kit are in $kit/AGENTS.md"
else
  cp "$kit/AGENTS.md" "$home/AGENTS.md"
  echo "installed $home/AGENTS.md"
fi

cat <<EOF

Left to you, once:
  1. Merge $kit/config.example.yaml into $home/config.yaml
  2. Put your secrets into $home/.env, see $kit/env.example
  3. Start the gateway: hermes gateway
  4. Send the message in $kit/BOOTSTRAP.md
EOF
