---
name: collect-session
description: Launch an opt-in project Codex session with durable structured logs, and optionally associate benchmark measurements and source snapshots with that session. Use for experiment collection, provenance, and comparing runs across code edits.
---

Use the bundled `scripts/session-log` executable. It needs Python 3.9+, Git, and a Codex CLI with `exec --json` and `exec resume`. Run `./sync-codex.sh` from the agent-trace-skills repository to install it, or copy this skill directory to another project.

## Start a collection

From the project checkout, point SESSION_LOG_ROOT at a private persistent directory visible at the same path in each participating pane. Choose a host bind mount or durable volume in a container. Use an ignored directory if it is inside the checkout. The launcher records the resolved checkout path, so run both panes in the same container/worktree.

```sh
export SESSION_LOG_ROOT=/persistent/project/session-logs
rec="${CODEX_HOME:-$HOME/.codex}/skills/collect-session/scripts/session-log"
"$rec" launch 'Inspect the attention benchmark and explain the measured workload.'
```

The launcher prints an export line for the second pane. Paste it into that pane, set `rec` there too, and run commands from the project checkout. Each launch gets a separate UUID. An interactive terminal accepts follow-up prompts against the same Codex thread. Empty input finishes the session. This entry point uses Codex exec's event stream. Ordinary TUI and desktop chats are outside its collection scope.

## Read or filter later

```sh
"$rec" transcript
"$rec" transcript | jq -c 'select(.kind == "human")'
"$rec" transcript | jq -c 'select(.payload.type? == "item.completed") | .payload.item'
```

The session manifest contains the native thread ID. The transcript is append-only JSONL in emission order. The wrapper records the supplied prompt and child exit code separately and retains the CLI event payload. For command executions, the started item describes the agent action and the completed item carries output and exit status under the same item ID. Use event type and item ID to interpret other tool types. Keep the original stream for future filters.

## Attach a benchmark

```sh
"$rec" bench -- python3 benchmarks/my_attention_case.py
"$rec" list
"$rec" compare "$FIRST_BENCH_ID" "$SECOND_BENCH_ID"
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
