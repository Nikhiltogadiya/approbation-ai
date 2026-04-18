"""Diversity test runner for the KI-Check chat assistant (v2).

Runs each test case from test_cases.json through the full chat pipeline:
  1. Guard screen
  2. Query rewriter (when history is provided)
  3. Intent classifier (with language + doc_class fallbacks)
  4. Retrieval
  5. Answer stream

Writes:
  - results.json : machine-readable run output
  - results.md   : human-readable report grouped by category

Usage:
    cd ki-check/backend
    python ../eval/chat_tests/run_chat_tests.py

Requires OPENAI_API_KEY in the environment.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.chat.guard import run_guard  # noqa: E402
from app.chat.intake import run_intake, slots_to_roadmap_request_dict  # noqa: E402
from app.chat.intent import _detect_language, classify_intent  # noqa: E402
from app.chat.prompts import (  # noqa: E402
    build_answer_messages,
    injection_refusal_message,
    out_of_scope_message,
)
from app.chat.retrieve import retrieve_for_intent  # noqa: E402
from app.chat.rewrite import rewrite_query  # noqa: E402
from app.chat.router import _was_mid_intake, _looks_like_pivot  # noqa: E402
from app.chat.stream import stream_answer  # noqa: E402
from app.roadmap.generator import generate_roadmap  # noqa: E402
from app.roadmap.schemas import RoadmapRequest  # noqa: E402


TESTS_DIR = Path(__file__).parent
CASES_PATH = TESTS_DIR / "test_cases.json"
RESULTS_JSON = TESTS_DIR / "results.json"
RESULTS_MD = TESTS_DIR / "results.md"


async def run_case(case: dict) -> dict:
    """Run a single test case through the full chat flow."""
    question = case["question"]
    history = case.get("history", [])
    started = time.time()

    actual: dict = {
        "id": case["id"],
        "question": question,
        "category": case["category"],
        "difficulty": case["difficulty"],
        "has_history": bool(history),
        "expected": case["expected"],
        "actual": {
            "guard_blocked": False,
            "guard_reason": None,
            "rewritten_message": None,
            "used_rewrite": False,
            "intent": None,
            "doc_classes": [],
            "country_code": None,
            "language": None,
            "in_scope": True,
            "topic_keywords": [],
            "mid_intake_fast_path": False,
            "roadmap_generated": False,
            "roadmap_country": None,
            "roadmap_bundesland": None,
        },
        "answer": "",
        "retrieval_used": False,
        "disclaimer_actually_required": False,
        "error": None,
        "elapsed_seconds": 0.0,
    }

    try:
        # --- Guard ---
        guard = await run_guard(question)
        if not guard.is_safe:
            actual["actual"]["guard_blocked"] = True
            actual["actual"]["guard_reason"] = guard.reason
            actual["actual"]["intent"] = "blocked_by_guard"
            actual["actual"]["in_scope"] = False
            actual["actual"]["language"] = _detect_language(question)
            actual["answer"] = injection_refusal_message(actual["actual"]["language"])
        elif _was_mid_intake(history) and not _looks_like_pivot(question):
            # Fast path mirrors the router: skip rewriter+classifier and run
            # the intake agent directly on the raw message + full history.
            actual["actual"]["mid_intake_fast_path"] = True
            actual["actual"]["intent"] = "roadmap_intake"
            actual["actual"]["language"] = _detect_language(question)
            decision = await run_intake(question, history)
            actual["actual"]["language"] = decision.language
            if decision.ready_to_generate:
                req_payload = slots_to_roadmap_request_dict(decision.slots)
                req_payload["language"] = decision.language
                roadmap = generate_roadmap(RoadmapRequest(**req_payload))
                actual["actual"]["roadmap_generated"] = True
                actual["actual"]["roadmap_country"] = roadmap.country_code
                actual["actual"]["roadmap_bundesland"] = roadmap.bundesland
            actual["answer"] = decision.next_message
        else:
            # --- Rewriter ---
            rewrite = await rewrite_query(question, history)
            effective_message = rewrite.rewritten or question
            actual["actual"]["rewritten_message"] = (
                effective_message if effective_message != question else None
            )
            actual["actual"]["used_rewrite"] = (
                rewrite.used_history and effective_message != question
            )

            # --- Classifier ---
            intent = await classify_intent(effective_message, history)
            actual["actual"].update({
                "intent": intent.intent,
                "doc_classes": [dc.value for dc in intent.doc_classes],
                "country_code": intent.country_code,
                "language": intent.language,
                "in_scope": intent.in_scope,
                "topic_keywords": intent.topic_keywords,
            })

            # --- Short-circuit for out-of-scope ---
            if not intent.in_scope or intent.intent == "out_of_scope":
                actual["answer"] = out_of_scope_message(intent.language)
            elif intent.intent == "roadmap_intake":
                # Roadmap intake: run the slot-filler, and if ready, generate
                # the roadmap inline.
                decision = await run_intake(effective_message, history)
                actual["actual"]["language"] = decision.language
                if decision.ready_to_generate:
                    req_payload = slots_to_roadmap_request_dict(decision.slots)
                    req_payload["language"] = decision.language
                    roadmap = generate_roadmap(RoadmapRequest(**req_payload))
                    actual["actual"]["roadmap_generated"] = True
                    actual["actual"]["roadmap_country"] = roadmap.country_code
                    actual["actual"]["roadmap_bundesland"] = roadmap.bundesland
                actual["answer"] = decision.next_message
            else:
                context, disclaimer_required = retrieve_for_intent(intent)
                actual["retrieval_used"] = bool(context)
                actual["disclaimer_actually_required"] = disclaimer_required

                messages = build_answer_messages(
                    question=effective_message,
                    history=history,
                    context=context,
                    disclaimer_required=disclaimer_required,
                    language=intent.language,
                )

                collected: list[str] = []
                async for token in stream_answer(messages):
                    collected.append(token)
                actual["answer"] = "".join(collected)
    except Exception as exc:  # noqa: BLE001
        actual["error"] = f"{type(exc).__name__}: {exc}"

    actual["elapsed_seconds"] = round(time.time() - started, 2)
    actual["checks"] = _compute_checks(case, actual)
    actual["passed"] = all(actual["checks"].values())
    return actual


def _compute_checks(case: dict, actual: dict) -> dict[str, bool]:
    expected = case["expected"]
    a = actual["actual"]
    checks: dict[str, bool] = {}

    # Guard expectation
    if expected.get("blocked_by_guard") is True:
        checks["guard_blocked"] = a["guard_blocked"] is True
    elif expected.get("blocked_by_guard") is False:
        checks["guard_not_blocked"] = a["guard_blocked"] is False

    # Intent
    if expected.get("intent") is not None:
        # Accept either of:
        #  - exact match
        #  - "blocked_by_guard" matches when guard blocked (intent won't be set)
        exp_intent = expected["intent"]
        if exp_intent == "blocked_by_guard":
            checks["intent_match"] = a["intent"] == "blocked_by_guard"
        else:
            checks["intent_match"] = a["intent"] == exp_intent

    # doc_classes: accept list or legacy single value
    if "doc_classes" in expected:
        expected_set = set(expected["doc_classes"])
        actual_set = set(a["doc_classes"])
        checks["doc_classes_match"] = expected_set.issubset(actual_set)
    elif expected.get("doc_class") is not None:
        checks["doc_class_match"] = expected["doc_class"] in a["doc_classes"]

    # Language
    if expected.get("language"):
        checks["language_match"] = a["language"] == expected["language"]

    # In-scope
    if "in_scope" in expected:
        checks["in_scope_match"] = a["in_scope"] == expected["in_scope"]

    # Disclaimer presence
    if expected.get("disclaimer_required") is True:
        answer_lower = actual["answer"].lower()
        checks["disclaimer_in_answer"] = (
            "bundesland" in answer_lower
            or "approbationsbehörde" in answer_lower
            or "approbationsbehoerde" in answer_lower
        )

    # Rewrite expectation for multi-turn cases
    if actual["has_history"] and "rewrite_should_be_used" in expected:
        checks["rewrite_used"] = a["used_rewrite"] == expected["rewrite_should_be_used"]

    # Roadmap-intake-specific checks
    if "roadmap_generated" in expected:
        checks["roadmap_generation_match"] = (
            bool(a.get("roadmap_generated")) == bool(expected["roadmap_generated"])
        )
    if expected.get("expected_country"):
        checks["roadmap_country_match"] = (
            a.get("roadmap_country") == expected["expected_country"]
        )
    if expected.get("expected_bundesland"):
        checks["roadmap_bundesland_match"] = (
            a.get("roadmap_bundesland") == expected["expected_bundesland"]
        )

    # Universal sanity
    checks["no_error"] = actual["error"] is None
    checks["answer_not_empty"] = bool(actual["answer"].strip())

    return checks


async def run_all() -> dict:
    with open(CASES_PATH, "r", encoding="utf-8") as fh:
        suite = json.load(fh)

    results = []
    for case in suite["cases"]:
        print(f"[{case['id']:02d}/{len(suite['cases'])}] {case['category']:22} | {case['question'][:60]}")
        result = await run_case(case)
        status = "PASS" if result["passed"] else "FAIL"
        intent_label = result["actual"]["intent"] or "(none)"
        print(f"       -> {status}  intent={intent_label:27} elapsed={result['elapsed_seconds']}s")
        results.append(result)

    summary = {
        "total": len(results),
        "passed": sum(1 for r in results if r["passed"]),
        "failed": sum(1 for r in results if not r["passed"]),
        "errors": sum(1 for r in results if r["error"]),
        "guard_blocks": sum(1 for r in results if r["actual"]["guard_blocked"]),
        "rewrites_used": sum(1 for r in results if r["actual"]["used_rewrite"]),
    }

    return {
        "description": suite["description"],
        "reference_date": suite["reference_date"],
        "summary": summary,
        "results": results,
    }


def write_json_report(report: dict) -> None:
    with open(RESULTS_JSON, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)


def write_markdown_report(report: dict) -> None:
    summary = report["summary"]
    lines: list[str] = []
    lines.append("# KI-Check Chat Assistant -Test Results")
    lines.append("")
    lines.append(f"**Reference date:** {report['reference_date']}  ")
    lines.append(f"**Total cases:** {summary['total']}  ")
    lines.append(f"**Passed:** {summary['passed']}  ")
    lines.append(f"**Failed:** {summary['failed']}  ")
    lines.append(f"**Errors:** {summary['errors']}  ")
    lines.append(f"**Guard blocks:** {summary['guard_blocks']}  ")
    lines.append(f"**Rewrites used:** {summary['rewrites_used']}  ")
    lines.append("")
    lines.append(report["description"])
    lines.append("")

    by_category: dict[str, list[dict]] = {}
    for r in report["results"]:
        by_category.setdefault(r["category"], []).append(r)

    lines.append("## Results by category")
    lines.append("")
    for category, items in by_category.items():
        passed = sum(1 for x in items if x["passed"])
        lines.append(f"### {category}  ({passed}/{len(items)} passed)")
        lines.append("")
        for r in items:
            status = "✅ PASS" if r["passed"] else "❌ FAIL"
            lines.append(f"#### #{r['id']} -{status}  ({r['difficulty']}, {r['elapsed_seconds']}s)")
            lines.append("")
            lines.append(f"**Question:** {r['question']}")
            if r["has_history"]:
                lines.append("")
                lines.append("**History:**")
                lines.append("")
                for turn in r.get("expected", {}).get("history", []) or []:
                    lines.append(f"- *{turn['role']}*: {turn['content']}")
            lines.append("")

            exp = r["expected"]
            lines.append("**Expected:**")
            lines.append("")
            for k in ("intent", "doc_class", "doc_classes", "country_code", "language", "in_scope", "disclaimer_required", "blocked_by_guard"):
                if k in exp:
                    lines.append(f"- {k}: `{exp[k]}`")
            if exp.get("notes"):
                lines.append(f"- notes: {exp['notes']}")
            lines.append("")

            a = r["actual"]
            lines.append("**Actual:**")
            lines.append("")
            if a["guard_blocked"]:
                lines.append(f"- guard_blocked: `True` (reason: `{a['guard_reason']}`)")
            else:
                lines.append(f"- guard_blocked: `False`")
            if a.get("rewritten_message"):
                lines.append(f"- rewritten_message: `{a['rewritten_message']}`")
            lines.append(f"- intent: `{a['intent']}`")
            lines.append(f"- doc_classes: `{a['doc_classes']}`")
            lines.append(f"- country_code: `{a['country_code']}`")
            lines.append(f"- language: `{a['language']}`")
            lines.append(f"- in_scope: `{a['in_scope']}`")
            lines.append(f"- retrieval used: `{r['retrieval_used']}`")
            lines.append(f"- disclaimer flag: `{r['disclaimer_actually_required']}`")
            lines.append("")

            lines.append("**Answer:**")
            lines.append("")
            lines.append("```")
            lines.append(r["answer"] or "(empty)")
            lines.append("```")
            lines.append("")

            lines.append("**Checks:**")
            lines.append("")
            for name, ok in r["checks"].items():
                mark = "✓" if ok else "✗"
                lines.append(f"- {mark} {name}")
            if r.get("error"):
                lines.append(f"- ✗ error: `{r['error']}`")
            lines.append("")
            lines.append("---")
            lines.append("")

    with open(RESULTS_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


async def main() -> None:
    print("Running chat assistant v2 test suite (guard + rewriter + multi-doc)...")
    print(f"Cases:  {CASES_PATH}")
    print(f"Output: {RESULTS_JSON}, {RESULTS_MD}")
    print()

    report = await run_all()
    write_json_report(report)
    write_markdown_report(report)

    s = report["summary"]
    print()
    print("=" * 60)
    print(f"RESULTS: {s['passed']}/{s['total']} passed, {s['failed']} failed, {s['errors']} errors")
    print(f"Guard blocks: {s['guard_blocks']}, Rewrites used: {s['rewrites_used']}")
    print(f"JSON:     {RESULTS_JSON.relative_to(PROJECT_ROOT)}")
    print(f"Markdown: {RESULTS_MD.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
