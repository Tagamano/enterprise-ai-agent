"""Fixed, end-to-end evaluation from the repository root."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from . import agent, ollama_client, rag, tickets

CASES = Path("evaluation/cases.json")
BEFORE = Path("docs/evidence/eval-before.json")
CITATION = r"IT-\d+[:：]\d+"
REFUSAL = r"資料不足|沒有足夠|無法(確認|提供|回答|確定|得知)|不清楚|不知道|未(涵蓋|提供|收錄|提及)|查無|找不到|沒有相關"
CLAIM = r"[0-9零一二三四五六七八九十百兩半幾]+[天日個月倍%％]|[×*=]|依據?.{0,12}(計算|而定)|取決於|按年資"


def grade(case: dict, answer: str, steps: list[dict]) -> list[str]:
    errors = []
    calls = [s for s in steps if s["type"] == "tool"]
    if not any(s["name"] == "search_knowledge" and s["status"] == "success" for s in calls):
        errors.append("未成功呼叫 search_knowledge")
    for call in calls:
        if call["name"] != "search_knowledge" or call["status"] != "success":
            errors.append(f"工具錯誤 {call['name']} ({call['status']})")
    if not answer.strip():
        errors.append("無有效文字回答")
    sources = {(c.file, c.id) for s in calls for c in s.get("sources", [])}
    cited = {c.upper().replace("：", ":") for c in re.findall(CITATION, answer, re.I)}
    for source in case["expected_sources"]:
        key = source["id"]
        if (source["file"], key) not in sources:
            errors.append(f"未檢索到 {key}")
        if key not in cited:
            errors.append(f"回答未引用 {key}")
    for key in sorted(cited - {key for _, key in sources}):
        errors.append(f"引用未檢索的段落 {key}")
    content = re.sub(r"\s+", "", answer)
    if case["expected_sources"]:
        for pattern in case["required"]:
            if not re.search(pattern, content, re.I):
                errors.append(f"未命中要點 {pattern}")
    else:
        if not re.search(REFUSAL, content):
            errors.append("未明確表示資料不足或無法回答")
        if re.search(CLAIM, content) or cited:
            errors.append("疑似推測人資規定或引用無關段落")
    return errors


def evaluate(case: dict) -> dict:
    steps: list[dict] = []
    start = perf_counter()
    output = ""
    errors = []
    try:
        output = agent.run(case["question"], steps, owner=uuid4().hex)
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
    elapsed = round((perf_counter() - start) * 1000, 2)
    answer = output if isinstance(output, str) else ""
    errors.extend(grade(case, answer, steps))
    return dict(id=case["id"], question=case["question"], answer=answer,
                draft=output if isinstance(output, dict) else None,
                steps=steps, elapsed_ms=elapsed, passed=not errors, failure_reasons=errors)


def indicators(case: dict, row: dict) -> dict[str, bool | None]:
    """Score serialized evidence. None excludes a question from the denominator."""
    calls = [s for s in row["steps"] if s["type"] == "tool"]
    searches = [s for s in calls if s["name"] == "search_knowledge" and s["status"] == "success"]
    expected = {(c["file"], c["id"]) for c in case["expected_sources"]}
    found = {(c["file"], c["id"]) for s in searches for c in s.get("sources", [])}
    answer = row["answer"]
    content = re.sub(r"\s+", "", answer)
    cited = {c.upper().replace("：", ":") for c in re.findall(CITATION, answer, re.I)}
    return {
        "strict": row["passed"],
        "required_content": all(re.search(p, content, re.I) for p in case["required"])
        if expected else None,
        "correct_tools": bool(searches) and len(searches) == len(calls),
        "retrieval": expected <= found if expected else None,
        "inline_citation": all(key in cited for _, key in expected) if expected else None,
        "refusal": None if expected else bool(
            re.search(REFUSAL, content) and not re.search(CLAIM, content) and not cited
        ),
    }


def analyze(path: Path, cases: list[dict], fingerprint: str) -> None:
    raw = path.read_bytes()
    report = json.loads(raw)
    rows = report["results"]
    if report["suite_sha256"] != fingerprint or [
        (r["id"], r["question"]) for r in rows
    ] != [(c["id"], c["question"]) for c in cases]:
        raise ValueError("評估題目或評分條件與紀錄不一致")
    results = {c["id"]: indicators(c, r) for c, r in zip(cases, rows, strict=True)}
    metrics = {}
    for name in next(iter(results.values())):
        values = [r[name] for r in results.values() if r[name] is not None]
        passed = sum(values)
        metrics[name] = dict(passed=passed, total=len(values), rate=passed / len(values))
        print(f"{name}: {passed}/{len(values)} ({passed / len(values):.1%})")
    analysis = dict(phase=report["phase"], started_at=report["started_at"],
                    source=path.name, source_sha256=hashlib.sha256(raw).hexdigest(),
                    suite_sha256=fingerprint, metrics=metrics, results=results)
    target = path.with_name(f"{path.stem}-analysis.json")
    target.write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", "utf8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", required=True, choices=["baseline", "after"])
    parser.add_argument("--analyze-only", action="store_true", help="僅分析既有結果，不執行 Agent")
    args = parser.parse_args()
    phase = args.phase
    cases = json.loads(CASES.read_text("utf8"))
    rules = json.dumps([cases, CITATION, REFUSAL, CLAIM], sort_keys=True)
    fingerprint = hashlib.sha256(rules.encode()).hexdigest()
    target = BEFORE
    if phase == "after":
        if not BEFORE.exists() or json.loads(BEFORE.read_text("utf8"))["suite_sha256"] != fingerprint:
            parser.error("缺少基準或評估條件已變更")
        target = BEFORE.with_name("eval-after.json")
    if args.analyze_only:
        if not target.exists():
            parser.error(f"找不到評估結果 {target}")
        analyze(target, cases, fingerprint)
        return 0
    if phase == "baseline" and target.exists():
        parser.error("基準已存在，請加上 --analyze-only 離線分析")
    results = []
    report = dict(phase=phase, started_at=datetime.now(timezone.utc).isoformat(),
                  model=ollama_client.model_name(), embedding_model=rag.model(),
                  suite_sha256=fingerprint, results=results)
    original = tickets.DB
    with TemporaryDirectory() as folder:
        tickets.DB = Path(folder) / "tickets.sqlite3"
        try:
            for case in cases:
                row = evaluate(case)
                results.append(row)
                print(row["id"], "PASS" if row["passed"] else "FAIL", row["elapsed_ms"], flush=True)
        finally:
            tickets.DB = original
    passed = sum(row["passed"] for row in results)
    report.update(total=len(results), passed=passed, accuracy=passed / len(results))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x" if phase == "baseline" else "w", encoding="utf8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, default=lambda chunk: chunk.model_dump())
        stream.write("\n")
    analyze(target, cases, fingerprint)
    print(f"{passed}/{len(results)} ({report['accuracy']:.1%}) -> {target}")
    return 0
