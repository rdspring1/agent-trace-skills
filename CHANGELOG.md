# Changelog

## Unreleased

### Added

- The `collect-session` skill captures opt-in Codex transcripts and links benchmark invocations, source snapshots, measurements, and profiler paths by run ID.
- `sync-codex.sh` installs the repository's skills into the selected Codex home.
- Added per-worktree opt-in for ordinary Codex launches and native thread-ID capture via lifecycle hooks.
- Added active-run lookup for benchmarks and a NeMo code-SFT export for selected runs or individual decisions.
- Documented the Docker workflow for collecting into a mounted private Git clone and pushing completed runs explicitly.
- Added a top-level `enable.sh` script that derives a home-directory trajectory destination from the current Git worktree.

- Capture subagent lifecycle, visible reports, tool calls, and results under the parent run.

### Fixed

- Exclude inherited parent history when attributing actions to a forked subagent.

- Preserve Codex developer tool declarations as input context when exporting SFT examples.
