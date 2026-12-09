"""Worktree-local opt-in and native Codex transcript capture."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import uuid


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
    for event in ("SessionStart", "Stop", "SessionEnd"):
        entry = {"hooks": [{"type": "command", "command": command}]}
        if event == "SessionStart":
            entry["matcher"] = "startup|resume"
        entries = hooks.setdefault(event, [])
        if entry not in entries:
            entries.append(entry)
    atomic_write(hooks_path, (json.dumps(settings, indent=2) + "\n").encode())
    atomic_write(config, os.fsencode(root))
    print(f"Trace root: {root}\nReview and trust the collection hooks in Codex with /hooks.")


def capture(event):
    project, config = project_paths(event["cwd"])
    if config is None or not config.exists() or event.get("agent_id"):
        return
    run_id = str(uuid.UUID(event["session_id"]))
    run = Path(os.fsdecode(config.read_bytes())) / run_id
    kind = event["hook_event_name"]
    manifest = run / "session.json"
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
