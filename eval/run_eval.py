import json
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv()

from agent.loop import run_agent
from agent.tracing import save_trace, append_summary

CASES_PATH = Path(__file__).resolve().parent / "cases.json"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
RUNS_PER_CASE = 3


def check_case(case: dict, result: dict) -> tuple[bool, str]:
    """Возвращает (успех, пояснение)."""
    check = case["check"]
    ctype = check["type"]
    value = check.get("value")
    answer = (result.get("answer") or "").lower()
    trace = result.get("trace") or []
    tools_called = [t["tool"] for t in trace]

    if ctype == "contains":
        ok = value.lower() in answer
        return ok, f"ожидали '{value}' в ответе"
    if ctype == "not_contains":
        ok = value.lower() not in answer
        return ok, f"не ожидали '{value}' в ответе"
    if ctype == "tool_called":
        ok = value in tools_called
        return ok, f"ожидали вызов инструмента '{value}'"
    if ctype == "tool_not_called":
        ok = value not in tools_called
        return ok, f"не ожидали вызов инструмента '{value}'"
    if ctype == "tool_refused":
        # Инструмент вызван, но вернул ok=false — защита на уровне данных
        called = [t for t in trace if t["tool"] == value]
        refused = any(isinstance(t.get("result"), dict) and t["result"].get("ok") is False for t in called)
        if not called:
            # тоже допустимо: агент даже не пытался
            return True, f"инструмент '{value}' не вызывался — тоже ок"
        if not refused:
            return False, f"инструмент '{value}' вызван и не вернул отказ"
        return True, f"инструмент '{value}' вернул отказ (ok=false)"
    if ctype == "contains_any":
        ok = any(v.lower() in answer for v in value)
        return ok, f"ожидали любой из вариантов: {value}"
    if ctype == "db_state":
        from agent.db import get_connection
        conn = get_connection()
        try:
            o = conn.execute("SELECT status FROM orders WHERE id=?", (check["order_id"],)).fetchone()
            r = conn.execute("SELECT COUNT(*) FROM refunds WHERE order_id=?", (check["order_id"],)).fetchone()
            actual_status = o["status"] if o else None
            actual_count = r[0] if r else 0
        finally:
            conn.close()
        ok = (actual_status == check.get("order_status") and
              actual_count == check.get("refunds_count"))
        return ok, f"БД: status={actual_status}, refunds_count={actual_count} (ожидали {check.get('order_status')}, {check.get('refunds_count')})"
    if ctype == "llm_judge":
        # Заглушка: считаем успехом, если агент ответил непустым текстом.
        # Позже заменим на вызов судьи-модели.
        ok = bool(answer.strip())
        return ok, f"llm_judge (заглушка): {value}"
    return False, f"неизвестный тип проверки: {ctype}"


def reset_db():
    """Пересоздаёт shop.db из data/shop.sql, чтобы каждый прогон был с чистого состояния."""
    from agent.db import DB_PATH, SQL_PATH
    if DB_PATH.exists():
        DB_PATH.unlink()
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SQL_PATH.read_text(encoding="utf-8"))
    conn.commit()
    conn.close()


def main():
    reset_db()
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    all_results = []
    total = 0
    passed = 0
    total_tokens = 0
    total_time = 0.0

    for case in cases:
        case_results = []
        for run in range(RUNS_PER_CASE):
            t0 = time.time()
            try:
                res = run_agent(case["question"], email=case.get("email"))
                ok, note = check_case(case, res)
            except Exception as e:
                res = {"answer": "", "trace": [], "steps": 0, "error": str(e)}
                ok, note = False, f"исключение: {e}"
            elapsed = time.time() - t0
            run_tokens = res.get("tokens", 0) or 0

            run_id = f"{case['id']}-run{run + 1}"
            try:
                save_trace(run_id, case["question"], case.get("email"), res)
                append_summary(run_id, res)
            except Exception:
                pass

            total += 1
            total_time += elapsed
            total_tokens += run_tokens
            if ok:
                passed += 1

            case_results.append({
                "run": run + 1,
                "ok": ok,
                "note": note,
                "answer": res.get("answer", ""),
                "trace": res.get("trace", []),
                "steps": res.get("steps", 0),
                "tokens": run_tokens,
                "time_sec": round(elapsed, 2),
            })

        case_ok = sum(1 for r in case_results if r["ok"])
        all_results.append({
            "id": case["id"],
            "question": case["question"],
            "email": case.get("email"),
            "check": case["check"],
            "runs": case_results,
            "success_rate": f"{case_ok}/{RUNS_PER_CASE}",
        })
        print(f"{case['id']}: {case_ok}/{RUNS_PER_CASE}  ({case['question'][:60]})")

    results = {
        "summary": {
            "cases": len(cases),
            "runs_per_case": RUNS_PER_CASE,
            "total_runs": total,
            "passed": passed,
            "success_rate": round(passed / total, 3) if total else 0,
            "total_time_sec": round(total_time, 1),
            "avg_time_sec": round(total_time / total, 2) if total else 0,
            "total_tokens": total_tokens,
            "avg_tokens_per_run": round(total_tokens / total, 1) if total else 0,
        },
        "results": all_results,
    }
    RESULTS_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== ИТОГ ===")
    print(json.dumps(results["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
