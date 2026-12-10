# agent-trace-skills

Collect Codex sessions and benchmark evidence for supervised fine-tuning and evaluation. Store trajectories under your home directory or in a **separate private Git repository**. Engineers can review and push a completed run using ordinary Git.

## Install once per environment

Run `./sync-codex.sh` from this repository. Add the following directory to your shell's PATH. The recorder requires Python 3.9+, Git, and a Codex CLI with project lifecycle hooks. Interactive capture was exercised with Codex CLI 0.174.0.

```sh
export PATH="${CODEX_HOME:-$HOME/.codex}/skills/collect-session/scripts:$PATH"
```

## Enable once per worktree

For home-directory storage, run the top-level script from your agent-trace-skills clone while inside the target checkout:

```sh
cd /workspace/pytorch/aten
/path/to/agent-trace-skills/enable.sh
```

This mirrors the absolute Git worktree path under `~/trajectories`. In this example, each session gets `~/trajectories/workspace/pytorch/<RUN_ID>/transcript.jsonl`.

For a shared destination, clone your private trace repository onto persistent storage. In Docker, bind-mount the clone at a stable path such as `/persistent/agent-traces`. A clone created inside the container should also live on that mount. Both panes should see the same project checkout and mounted path.

```sh
git clone <private-traces-remote> /persistent/agent-traces
cd /workspace/pytorch
session-log enable --root /persistent/agent-traces/projects/pytorch/runs
codex
```

Enable writes the destination under this worktree's Git metadata and adds collection handlers to `.codex/hooks.json`. The handlers reference the local recorder installation. Review the project and trust the handlers in Codex with `/hooks`, then start a fresh session. Future ordinary launches in the enabled checkout use their native thread ID as the run ID. The local setting belongs to this worktree. Run `session-log disable` to stop collection here.

## Use another pane

```sh
cd /workspace/pytorch
session-log status
session-log bench -- python3 benchmarks/transformer/sdpa.py
```

With one active recorded thread, the benchmark attaches automatically. For multiple threads, copy an ID from `status` and use `session-log bench --run "$RUN_ID" -- …`. An unclean shutdown can leave a thread marked active. Select the intended ID explicitly in that case. Run `RUN_ID=<uuid> session-log transcript` to read its JSONL. Codex checkpoints transcripts at turn completion and normal session end.

## Send a completed run upstream

In the trace clone, inspect the transcript and source patch, then stage just the selected run. Run directories can contain prompts, tool output, uncommitted source, and profiler data.

```sh
cd /persistent/agent-traces
RUN_ID=<completed-run-uuid>
git add -- "projects/pytorch/runs/$RUN_ID"
git diff --cached --stat
git commit -m "Record PyTorch run $RUN_ID"
git push
```

Collection writes local files. The commands above are the explicit publication step. For large profiler files, configure Git LFS on the trace remote before adding them.

## Filter, then export

Start with one completed run. Each exported row contains preceding role-labelled history in `input`, the assistant decision in `output`, and its source `run_id` and `event_line`. Benchmark results from other panes stay outside the training context unless the conversation itself contains them.

```sh
session-log export --root projects/pytorch/runs --run "$RUN_ID" --output examples.jsonl
```

For a curated dataset, pass `--selection selected.jsonl` in place of `--run`. Each selection row identifies one assistant decision, for example `{"run_id":"<uuid>","event_line":11}`. The exporter retains earlier events as context and writes only the selected targets. The resulting JSONL is input to NeMo Skills' code-SFT preparation step. Pick the model tokenizer and prompt template there. See the [NeMo code-SFT configuration](https://github.com/NVIDIA-NeMo/Skills/blob/main/nemo_skills/training/data_preparation_utils/config/code_sft.yaml) and the [skill guide](skills/collect-session/SKILL.md).
