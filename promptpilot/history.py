from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

from .engine import PromptResult


def get_history_path() -> Path:
    base = Path(os.environ.get("PROMPTPILOT_HOME") or Path.home() / ".promptpilot")
    return base / "history.jsonl"


def save_prompt(result: PromptResult) -> dict[str, Any]:
    history_path = get_history_path()
    history_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "id": f"{int(time.time()):x}-{uuid.uuid4().hex[:6]}",
        "savedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "type": result.type,
        "original": result.original,
        "prompt": result.prompt,
        "options": result.options,
        "score": result.score,
    }
    with history_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def read_history(limit: int = 20) -> list[dict[str, Any]]:
    history_path = get_history_path()
    if not history_path.exists():
        return []
    records: list[dict[str, Any]] = []
    with history_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and isinstance(record.get("id"), str) and isinstance(record.get("prompt"), str):
                records.append(record)
    return list(reversed(records[-max(1, limit):]))


def find_prompt(prompt_id: str) -> dict[str, Any]:
    prefix = prompt_id.strip()
    if not prefix:
        raise ValueError('Provide a prompt ID from "promptpilot history".')
    matches = [record for record in read_history(1_000_000) if record["id"].startswith(prefix)]
    if not matches:
        raise ValueError(f'No saved prompt starts with "{prefix}".')
    if len(matches) > 1:
        raise ValueError(f'The ID "{prefix}" is ambiguous. Use more characters.')
    return matches[0]
