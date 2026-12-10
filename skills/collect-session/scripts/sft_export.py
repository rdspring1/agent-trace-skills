"""Convert selected recorded interactions to NeMo code-SFT input/output rows."""
import json
import os
from pathlib import Path
import tempfile
import uuid


def messages(row, native):
    if native:
        payload = row.get("payload", {})
        if row.get("type") == "event_msg" and payload.get("type") == "user_message":
            yield "user", payload["message"]
        if row.get("type") == "event_msg" and payload.get("type") == "item_completed":
            item = payload["item"]
            if item["type"] == "UserMessage":
                if any(part["type"] != "text" for part in item["content"]):
                    raise ValueError("multimodal user input requires a compatible exporter")
                yield "user", "".join(part["text"] for part in item["content"])
        if row.get("type") == "compacted":
            raise ValueError("compacted history needs a context-aware exporter")
        if row.get("type") != "response_item":
            return
        kind = payload.get("type")
        if kind == "message" and payload.get("role") == "assistant":
            yield "assistant", "".join(x["text"] for x in payload["content"] if x["type"] == "output_text")
        elif kind == "additional_tools" and payload.get("role") == "developer":
            yield "developer", {"type": kind, "tools": payload["tools"]}
        elif kind in ("function_call", "custom_tool_call"):
            yield "assistant", {k: payload[k] for k in ("type", "name", "arguments", "input", "call_id") if k in payload}
        elif kind in ("function_call_output", "custom_tool_call_output"):
            yield "tool", {"call_id": payload["call_id"], "output": payload["output"]}
        elif kind not in ("message", "reasoning"):
            raise ValueError(f"unsupported native response item {kind}; inspect the transcript")
        return
    data = row["payload"]
    if row["kind"] == "human":
        yield "user", data
    elif row["kind"] == "codex":
        event = data["type"]
        item = data.get("item", {})
        kind = item.get("type")
        if event == "item.completed" and kind == "agent_message":
            yield "assistant", item["text"]
        elif event == "item.started" and kind == "command_execution":
            yield "assistant", {"id": item["id"], "command": item["command"]}
        elif event == "item.completed" and kind == "command_execution":
            yield "tool", {"id": item["id"], "output": item["aggregated_output"], "exit_code": item["exit_code"]}
        elif event.startswith("item.") and kind not in ("agent_message", "command_execution", "reasoning"):
            raise ValueError(f"unsupported exec item {kind}; inspect the transcript before exporting")


def export_rows(root, ids, selection, output):
    selected = {}
    if selection:
        with selection.open() as manifest:
            for line in manifest:
                row = json.loads(line)
                selected.setdefault(row["run_id"], set()).add(row["event_line"])
        if not selected:
            raise ValueError("empty selection")
    else:
        selected = dict.fromkeys(ids)
    output = output.resolve()
    if any(output.is_relative_to(root / str(uuid.UUID(key))) for key in selected):
        raise ValueError("write the export outside the source run directories")
    count = 0
    # Publish only after every selected transcript converts successfully.
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        temp = Path(tmp) / "rows"
        with temp.open("w") as rows:
            for run_id, wanted in selected.items():
                run = root / str(uuid.UUID(run_id))
                meta = json.loads((run / "session.json").read_text())
                history = []
                has_user = False
                initial_count = count
                with (run / "transcript.jsonl").open() as source:
                    for line_number, line in enumerate(source, 1):
                        for role, content in messages(json.loads(line), meta.get("format") == "codex-native"):
                            if role == "user":
                                has_user = True
                            if role == "assistant" and has_user and content and (wanted is None or line_number in wanted):
                                example = {"input": json.dumps(history, ensure_ascii=False),
                                           "output": content if isinstance(content, str) else json.dumps(content),
                                           "run_id": run_id, "event_line": line_number}
                                rows.write(json.dumps(example, ensure_ascii=False) + "\n")
                                count += 1
                            if has_user or role == "developer":
                                history.append({"role": role, "content": content})
                if wanted is not None and count - initial_count != len(wanted):
                    raise ValueError(f"selection includes unavailable assistant targets in {run_id}")
                if count == initial_count:
                    raise ValueError(f"no supported training examples in {run_id}")
        os.replace(temp, output)
    print(f"Wrote {count} examples to {output}")
