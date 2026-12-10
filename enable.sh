#!/usr/bin/env bash
set -euo pipefail

if (( $# )); then
    echo 'Usage: enable.sh (run from inside the Git worktree)' >&2
    exit 2
fi

worktree=$(git rev-parse --show-toplevel)
repo_dir=$(cd -- "$(dirname -- "$0")" && pwd)
exec "$repo_dir/skills/collect-session/scripts/session-log" enable --root "$HOME/trajectories$worktree"
