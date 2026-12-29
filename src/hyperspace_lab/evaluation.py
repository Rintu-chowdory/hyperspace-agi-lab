"""Sequential, human-reviewed evaluation of local planning cases."""
from __future__ import annotations
import json
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from .planner import Planner

CASE_FILE = Path(__file__).resolve().parents[2] / "experiments" / "planner_cases.json"

def load_cases(path: str | Path = CASE_FILE) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("cases"), list):
        raise ValueError("Evaluation case file must contain a cases array.")
    seen: set[str] = set()
    for item in payload["cases"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
            raise ValueError("Every evaluation case needs a non-empty id.")
        if item["id"] in seen:
            raise ValueError(f"Duplicate evaluation case id: {item['id']}")
        seen.add(item["id"])
        if not isinstance(item.get("goal"), str) or not item["goal"].strip():
            raise ValueError(f"Case {item['id']} needs a non-empty goal.")
        if not isinstance(item.get("expected_properties", []), list):
            raise ValueError(f"Case {item['id']} expected_properties must be a list.")
    return payload["cases"]

def evaluate_case(case: dict[str, Any], planner: Planner, *, model: str,
                  max_tokens: int, timeout: float, memory_ids: list[int] | None = None) -> dict[str, Any]:
    started_wall = time.perf_counter_ns()
    started_cpu = time.process_time_ns()
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result: dict[str, Any] = {
        "case_id": case["id"], "goal": case["goal"], "status": "failed",
        "expected_properties": case.get("expected_properties", []),
        "human_review": {"required": True, "scored": False, "score_0_to_10": None, "notes": ""},
    }
    try:
        requirements = case.get("expected_properties", [])
        plan = planner.create_plan(case["goal"], model=model, max_tokens=max_tokens,
                                   memory_ids=memory_ids or [], requirements=requirements)
        plan_text = " ".join([plan.summary, *(task.title + " " + task.description + " " + task.success_criteria for task in plan.tasks), *plan.assumptions, *plan.risks]).casefold()
        matched = [item for item in requirements if item.casefold() in plan_text]
        missing = [item for item in requirements if item.casefold() not in plan_text]
        fallback_marker = "Some plan fields used safe defaults or were shortened to fit limits."
        used_fallbacks = fallback_marker in plan.assumptions
        vague_success_markers = ("human verifies", "review the result", "is reviewed", "works as expected")
        vague_success = [
            task.title for task in plan.tasks
            if any(marker in task.success_criteria.casefold() for marker in vague_success_markers)
        ]
        quality_flags = []
        if used_fallbacks:
            quality_flags.append("model_output_used_safe_defaults_or_truncation")
        if vague_success:
            quality_flags.append("success_criteria_may_be_too_vague")
        if missing:
            quality_flags.append("one_or_more_required_phrases_missing")
        if not 2 <= len(plan.tasks) <= 4:
            quality_flags.append("task_count_outside_required_range")
        normalized_titles = [task.title.casefold().strip() for task in plan.tasks]
        if len(normalized_titles) != len(set(normalized_titles)):
            quality_flags.append("duplicate_task_titles_detected")
        expected_ids = [f"R{index}" for index in range(1, len(requirements) + 1)]
        mapped_ids = [requirement_id for task in plan.tasks for requirement_id in task.requirement_ids]
        missing_ids = [requirement_id for requirement_id in expected_ids if requirement_id not in mapped_ids]
        unknown_ids = [requirement_id for requirement_id in mapped_ids if requirement_id not in expected_ids]
        if missing_ids or unknown_ids or len(mapped_ids) != len(set(mapped_ids)):
            quality_flags.append("requirement_id_mapping_incomplete_or_invalid")
        result.update(
            status="valid_plan", plan=plan.to_dict(),
            requirement_check={
                "method": "exact_phrase_presence_only_not_semantic_validation",
                "required_count": len(requirements),
                "matched_phrases": matched,
                "missing_phrases": missing,
                "status": "all_phrases_present" if not missing else "needs_human_review",
            },
            requirement_mapping={
                "method": "prompt_assigned_id_mapping_echoed_by_model_not_semantic_validation",
                "expected_ids": expected_ids,
                "mapped_ids": mapped_ids,
                "missing_ids": missing_ids,
                "unknown_ids": unknown_ids,
            },
            quality_diagnostics={
                "review_required": bool(quality_flags),
                "flags": quality_flags,
                "task_count": len(plan.tasks),
                "task_count_within_range": 2 <= len(plan.tasks) <= 4,
                "duplicate_task_titles_detected": "duplicate_task_titles_detected" in quality_flags,
                "fallbacks_or_truncation_detected": used_fallbacks,
                "possibly_vague_success_criteria": vague_success,
                "method": "deterministic_heuristics_only_not_semantic_quality_scoring",
            },
        )
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        response_excerpt = getattr(exc, "response_excerpt", None)
        if isinstance(response_excerpt, str):
            result["model_response_excerpt"] = response_excerpt
        duration_ns = getattr(exc, "inference_duration_ns", None)
        if isinstance(duration_ns, int):
            result["model_inference_duration_ns"] = duration_ns
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["metrics"] = {
        "wall_duration_ns": time.perf_counter_ns() - started_wall,
        "process_cpu_duration_ns": time.process_time_ns() - started_cpu,
        "peak_rss_platform_units": after,
        "peak_rss_delta_platform_units": max(0, after - before),
        "model": model, "max_tokens": max_tokens, "timeout_seconds": timeout,
        "memory_ids": memory_ids or [],
    }
    return result

def run_evaluation(cases: list[dict[str, Any]], planner: Planner, *, model: str,
                   max_tokens: int, timeout: float, memory_ids: list[int] | None = None) -> dict[str, Any]:
    """Run cases in order, never concurrently; human scoring remains separate."""
    results = [evaluate_case(case, planner, model=model, max_tokens=max_tokens,
                             timeout=timeout, memory_ids=memory_ids) for case in cases]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evaluation_type": "local_planner_sequential",
        "model": model, "max_tokens": max_tokens, "timeout_seconds": timeout,
        "execution_performed": False,
        "summary": {
            "total_cases": len(results),
            "valid_plans": sum(item["status"] == "valid_plan" for item in results),
            "failed_cases": sum(item["status"] == "failed" for item in results),
            "human_scored_cases": 0,
        },
        "results": results,
        "limitations": [
            "Expected properties require human review; no automatic semantic score is claimed.",
            "Peak RSS is process high-water mark in platform-specific units, not model-only memory.",
            "Results measure this configuration and machine, not general intelligence.",
        ],
    }
