#!/usr/bin/env bash
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
PACK_SKILL_PROG=pack_skill.sh exec python3 -I -B "$repo_root/scripts/pack_skill.py" "$@"
