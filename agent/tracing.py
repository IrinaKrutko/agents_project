"""Запись трейсов прогонов агента в JSONL."""
import json
import time
from pathlib import Path

TRACES_DIR = Path(__file__).resolve().parent.parent / "traces"
TRACES_DIR.mkdir(exist_ok=True)


def save_trace(run_id: str, question: str, email: str | None, result: dict) -> Path:
    """Сохраняет трейс одного прогона в traces/<run_id>.json."""
    record = {
        "run_id": run_id,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "question": question,
        "email": email,
        "steps": result.get("steps", 0),
        "tokens": result.get("tokens", 0),
        "answer": result.get("answer", ""),
        "trace": result.get("trace", []),
    }
    path = TRACES_DIR / f"{run_id}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def append_summary(run_id: str, result: dict) -> None:
    """Дописывает строку в общий JSONL-лог."""
    line = {
        "run_id": run_id,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "steps": result.get("steps", 0),
        "tokens": result.get("tokens", 0),
        "tools": [t["tool"] for t in result.get("trace", [])],
    }
    with (TRACES_DIR / "summary.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
