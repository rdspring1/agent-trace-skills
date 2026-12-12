---
name: collect-session
description: Launch an opt-in project Codex session with durable structured logs, and optionally associate benchmark measurements and source snapshots with that session. Use for experiment collection, provenance, and comparing runs across code edits.
---

Use the bundled `scripts/session-log` executable. It needs Python 3.9+, Git, and a Codex CLI with `exec --json` and `exec resume`. Run `./sync-codex.sh` from the agent-trace-skills repository to install it, or copy this skill directory to another project.

## Start a collection

For home-directory storage, run `/path/to/agent-trace-skills/enable.sh` from anywhere in the checkout. It mirrors the absolute worktree path under `~/trajectories/`. For a custom destination, run `session-log enable --root /persistent/agent-traces/projects/PROJECT/runs`. Use a separate private Git clone on a persistent mount for portable storage. Enable merges SessionStart, Stop, SessionEnd, SubagentStart, and SubagentStop handlers into the project's Codex hooks. Review and trust those handlers via `/hooks` and start a fresh Codex session. The root is stored per worktree. `session-log status` shows the destination and active IDs. `session-log disable` removes that opt-in.

An interactive run uses Codex's native thread ID as RUN_ID. Each checkpoint snapshots the transcript path supplied by Codex. Use `RUN_ID=<uuid> session-log transcript` to read it. The native transcript format depends on the Codex version. For the earlier streaming exec workflow, `SESSION_LOG_ROOT=/path/to/runs session-log launch 'prompt'` still emits the original human/Codex event envelopes.

Select completed runs or individual decisions for export. From any clone of the trace repo, use `session-log export --root projects/PROJECT/runs --run "$RUN_ID" --output examples.jsonl`. Inspect role-labelled context and assistant targets before training. Use `--selection selected.jsonl` to export specific run_id/event_line pairs. The initial adapter covers text and tool interactions; evaluate the tokenizer/template rendering for your training stack.

## Review delegated work

Re-run enable after updating and review the new hooks in Codex. Under the parent run, inspect `subagents/agent-*/turn-*-Subagent*.json` for lifecycle events and the final report. Each stop record names its filtered child transcript when Codex supplies one. A null transcript means only the hook metadata and final report were available. Child snapshots can contain previous turns. Use the native call IDs to pair actions and results. Keep child-only evidence separate from the parent training input until it is reported back.

For optimization experiments, ask participating agents to give brief visible updates about the hypothesis, the measurement that could distinguish it, and the outcome with its benchmark ID. Capture those updates as decision evidence.

## Attach a benchmark

```sh
session-log bench -- python3 benchmarks/my_attention_case.py
session-log list
session-log compare "$FIRST_BENCH_ID" "$SECOND_BENCH_ID"
```

The recorder creates a benchmark UUID and runs the command from the root of a private checkout materialized from HEAD plus a binary Git patch. The patch includes tracked edits, deletions, and new nonignored files, using a temporary index. Use relative project paths. Snapshots cover the main Git worktree. Submodule contents, ignored inputs, installed packages, and prebuilt libraries need their own provenance when they supply measured code. For compiled kernels, build or JIT from the snapshot and record the loaded binary digest and its build/source identity. A source patch alone cannot establish which installed binary executed.

A command automatically gets stdout, stderr, argv, exit status, and source metadata. For kernel measurements, instrument the benchmark at its measurement site to write JSON to `BENCH_RESULT` and save profiles under `BENCH_DIR`. For example:

```python
result = {
    "phase": "forward",
    "gpu_model": torch.cuda.get_device_name(q.device),
    "shapes": [list(t.shape) for t in (q, k, v)],
    "dtypes": [str(t.dtype) for t in (q, k, v)],
    "correct": passed_reference_check,
    "reference": reference_description,
    "samples": measured_samples,
    "unit": "us",
    "artifacts": profile_paths_relative_to_bench_dir,
}
Path(os.environ["BENCH_RESULT"]).write_text(json.dumps(result))
```

Record warmups separately. For training, identify forward, backward, or full-step time. For generation, distinguish prefill and decode. Preserve individual samples, the actual reference check, and any useful seed or tolerance. Compare like workloads on the same device. A missing result means the command supplied no measurements.

## Reconstruct a source snapshot

From the same repository with the recorded base commit available:

```sh
b="$SESSION_LOG_ROOT/$RUN_ID/benchmarks/$FIRST_BENCH_ID"
git worktree add --detach /path/to/fresh-checkout "$(jq -r .commit "$b/invocation.json")"
if test -s "$b/source.patch"; then
    git -C /path/to/fresh-checkout apply --binary "$b/source.patch"
fi
```

Each invocation records the SHA-256 of its patch. Archive the base Git history along with the run store if records must survive deletion of the repository.
