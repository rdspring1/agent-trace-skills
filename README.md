# agent-trace-skills

Reusable skills for capturing agent sessions and experiment results, and turning them into training and evaluation data.

[collect-session](skills/collect-session/SKILL.md) records the human prompts, agent actions, and tool results from a Codex session you explicitly launch. Each session gets a run ID. An engineer can use that ID in another pane to attach benchmark measurements and the source changes behind them. The structured records can be filtered later when selecting examples for supervised fine-tuning (SFT) or evaluation.

## Install for Codex

From this repository, run the sync script. It requires Bash and rsync and installs the bundled skills under `${CODEX_HOME:-$HOME/.codex}/skills/`. Rerun it after pulling updates.

```sh
./sync-codex.sh
```

## Record a session

From the Git checkout you want to record, choose a persistent log directory shared by both panes. The launcher requires Python 3.9+, Git, and a Codex CLI with JSON event output.

```sh
export SESSION_LOG_ROOT="$HOME/session-logs"
rec="${CODEX_HOME:-$HOME/.codex}/skills/collect-session/scripts/session-log"
"$rec" launch 'Inspect the attention benchmark and explain the workload.'
```

In a second pane in the same checkout, paste the launcher's printed export line. To read the transcript, run:

```sh
rec="${CODEX_HOME:-$HOME/.codex}/skills/collect-session/scripts/session-log"
"$rec" transcript
```

The [skill guide](skills/collect-session/SKILL.md) shows how to attach a benchmark, compare two invocations, and reconstruct source from a commit and patch. Benchmarks supply their own correctness results, timing samples, and profiler paths.
