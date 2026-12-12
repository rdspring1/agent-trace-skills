"""Worktree-local opt-in and native Codex transcript capture."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import uuid
from urllib.parse import quote


def project_paths(cwd):
    proc = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel", "--absolute-git-dir"],
                          capture_output=True, text=True)
    if proc.returncode:
        return None, None
    root, gitdir = proc.stdout.splitlines()
    return Path(root).resolve(), Path(gitdir) / "agent-trace-root"


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def enable(project, config, root, recorder):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=root):
        pass
    hooks_path = project / ".codex" / "hooks.json"
    hooks_path.parent.mkdir(exist_ok=True)
    settings = json.loads(hooks_path.read_text()) if hooks_path.exists() else {}
    hooks = settings.setdefault("hooks", {})
    command = shlex.join([str(recorder), "hook"])
    for event in ("SessionStart", "Stop", "SessionEnd", "SubagentStart", "SubagentStop"):
        entry = {"hooks": [{"type": "command", "command": command}]}
        if event == "SessionStart":
            entry["matcher"] = "startup|resume"
        entries = hooks.setdefault(event, [])
        if entry not in entries:
            entries.append(entry)
    atomic_write(hooks_path, (json.dumps(settings, indent=2) + "\n").encode())
    atomic_write(config, os.fsencode(root))
    print(f"Trace root: {root}\nReview and trust the collection hooks in Codex with /hooks.")


def capture_child(run, event):
    agent_id = event["agent_id"]
    turn_id = event["turn_id"]
    # Hook identifiers are opaque. Prefix encoded components to keep "." and ".." inert.
    child = run / "subagents" / ("agent-" + quote(agent_id, safe=""))
    child.mkdir(parents=True, exist_ok=True)
    kind = event["hook_event_name"]
    stem = "turn-" + quote(turn_id, safe="")
    record = {key: event.get(key) for key in ("session_id", "agent_id", "agent_type", "turn_id", "hook_event_name")}
    record["recorded_at"] = datetime.now(timezone.utc).isoformat()
    if kind == "SubagentStop":
        record["last_assistant_message"] = event.get("last_assistant_message")
        path = event.get("agent_transcript_path")
        record["transcript"] = None
        if path and Path(path).is_file():
            dest = child / (stem + ".jsonl")
            with Path(path).open("rb") as src, tempfile.NamedTemporaryFile(dir=child, delete=False) as out:
                for line in src:
                    if not line.endswith(b"\n"):
                        break
                    row = json.loads(line)
                    if row.get("type") != "response_item" or row.get("metadata", {}).get("inherited_user_message"):
                        # A forked rollout can include the parent's earlier tool calls and messages.
                        continue
                    item = row.get("payload", {})
                    if item.get("type") == "message":
                        if item.get("role") != "assistant" or item.get("channel") not in (None, "commentary", "final"):
                            continue
                        text = [part["text"] for part in item["content"] if part.get("type") == "output_text"]
                        if not text:
                            continue
                        row = {"timestamp": row.get("timestamp"), "type": "assistant_message", "text": text}
                    elif item.get("type") not in ("function_call", "function_call_output", "custom_tool_call",
                                                  "custom_tool_call_output"):
                        continue
                    out.write(json.dumps(row).encode() + b"\n")
            os.replace(out.name, dest)
            record["transcript"] = dest.name
    atomic_write(child / (stem + "-" + kind + ".json"), (json.dumps(record, indent=2) + "\n").encode())


def capture(event):
    project, config = project_paths(event["cwd"])
    if config is None or not config.exists():
        return
    run_id = str(uuid.UUID(event["session_id"]))
    run = Path(os.fsdecode(config.read_bytes())) / run_id
    kind = event["hook_event_name"]
    manifest = run / "session.json"
    if kind in ("SubagentStart", "SubagentStop"):
        if manifest.is_file():
            capture_child(run, event)
        return
    if event.get("agent_id"):
        return
    if kind == "SessionStart" and event.get("source") == "startup":
        run.mkdir(exist_ok=True)
    elif not manifest.exists():
        return
    metadata = {"project": str(project), "run_id": run_id, "thread_id": run_id,
                "format": "codex-native", "active": kind != "SessionEnd"}
    path = event.get("transcript_path")
    if path and Path(path).is_file():
        # Each checkpoint replaces the previous snapshot, including on resume.
        with Path(path).open("rb") as source, tempfile.NamedTemporaryFile(dir=run, delete=False) as tmp:
            for line in source:
                if not line.endswith(b"\n"):
                    break
                tmp.write(line)
        os.replace(tmp.name, run / "transcript.jsonl")
    elif kind != "SessionStart":
        raise ValueError(f"Codex supplied no readable transcript for {run_id}")
    atomic_write(manifest, (json.dumps(metadata, indent=2) + "\n").encode())
