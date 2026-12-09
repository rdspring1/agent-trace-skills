#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "$0")" && pwd)"
skills_dir="${CODEX_HOME:-$HOME/.codex}/skills"

for skill in "$repo_dir"/skills/*; do
    [[ -f "$skill/SKILL.md" ]] || continue
    dest="$skills_dir/$(basename "$skill")"
    mkdir -p "$dest"
    rsync -a "$skill/" "$dest/"
    printf 'Installed %s\n' "$dest"
done
