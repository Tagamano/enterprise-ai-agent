import json
import sys
from pathlib import Path

import pytest

from enterprise_ai_agent import evaluate as ev

CASES = json.loads(ev.CASES.read_text("utf8"))
CHUNKS = {c.id: c for c in ev.rag.read_chunks(Path("knowledge"))}


def search(*ids: str) -> dict:
    return dict(type="tool", name="search_knowledge", status="success",
                sources=[CHUNKS[key] for key in ids])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_reference_matches_knowledge_and_rubric(case: dict) -> None:
    ids = [source["id"] for source in case["expected_sources"]]
    answer = case["reference"] + " ".join(ids)
    assert ev.grade(case, answer, [search(*ids)]) == []
    assert ev.grade(case, answer, [])


def test_citation_and_content_are_independent() -> None:
    case = CASES[6]
    answer = case["reference"]
    steps = [search("IT-005:1", "IT-005:2")]
    assert ev.grade(case, answer, steps)
    assert ev.grade(case, "IT-005:1 IT-005:2", steps)
    assert ev.grade(case, answer + "IT-005:1 IT-005:2", [search("IT-005:1")])
    assert ev.grade(case, answer + "IT-005:1 IT-005:2 IT-999:1", steps)


@pytest.mark.parametrize("answer", ["", "請問人資", "無法確認，可能有七天", "資料不足，依年資計算"])
def test_invalid_refusal(answer: str) -> None:
    assert ev.grade(CASES[-1], answer, [search()])


def test_wrong_tool() -> None:
    calls = [search(), dict(type="tool", name="create_ticket", status="pending")]
    assert ev.grade(CASES[-1], "無法確認", calls)


def test_error_is_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(question: str, steps: list[dict], owner: str) -> str:
        raise ev.agent.LimitError("limit")

    monkeypatch.setattr(ev.agent, "run", fail)
    result = ev.evaluate(CASES[0])
    assert not result["passed"]
    assert "LimitError" in result["failure_reasons"][0]
    assert result["elapsed_ms"] >= 0


def test_partial_retrieval_and_mixed_tools() -> None:
    row = dict(answer="IT-005:1 IT-005：2", passed=False, steps=[
        dict(type="tool", name="search_knowledge", status="success",
             sources=[CHUNKS["IT-005:1"].model_dump()]),
        dict(type="tool", name="create_ticket", status="pending"),
    ])
    assert ev.indicators(CASES[6], row) == dict(
        strict=False, required_content=False, correct_tools=False,
        retrieval=False, inline_citation=True, refusal=None,
    )


def test_offline_and_after_use_same_metrics(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = tmp_path / "eval-before.json"
    monkeypatch.setattr(ev, "BEFORE", before)

    def sample(case: dict) -> dict:
        sources = case["expected_sources"]
        steps = [dict(type="tool", name="search_knowledge", status="success",
                      sources=sources)] if sources else []
        return dict(id=case["id"], question=case["question"], passed=False,
                    answer=case["reference"], steps=steps, elapsed_ms=1)

    monkeypatch.setattr(ev, "evaluate", sample)
    monkeypatch.setattr(sys, "argv", ["evaluate-agent", "--phase", "baseline"])
    assert ev.main() == 0
    original = before.read_bytes()
    with pytest.raises(SystemExit, match="2"):
        ev.main()
    monkeypatch.setattr(ev, "evaluate", lambda case: pytest.fail("unexpected agent run"))
    monkeypatch.setattr(sys, "argv", ["evaluate-agent", "--phase", "baseline", "--analyze-only"])
    assert ev.main() == 0
    baseline = json.loads((tmp_path / "eval-before-analysis.json").read_bytes())
    assert baseline["metrics"]["required_content"]["passed"] == 8
    assert baseline["metrics"]["correct_tools"]["total"] == 10
    assert baseline["metrics"]["retrieval"]["rate"] == 1
    assert baseline["metrics"]["inline_citation"]["rate"] == 0
    assert baseline["metrics"]["refusal"] == dict(passed=2, total=2, rate=1)
    assert baseline["metrics"]["strict"]["rate"] == 0
    monkeypatch.setattr(ev, "evaluate", sample)
    monkeypatch.setattr(sys, "argv", ["evaluate-agent", "--phase", "after"])
    assert ev.main() == 0
    after = json.loads((tmp_path / "eval-after-analysis.json").read_bytes())
    assert after["metrics"] == baseline["metrics"]
    assert after["results"] == baseline["results"]
    assert before.read_bytes() == original
