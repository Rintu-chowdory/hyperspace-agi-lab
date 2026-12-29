"""Deterministic, descriptive analysis of explicitly recorded research history."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

_STOP = {"about", "after", "again", "also", "because", "before", "being", "between", "could", "does", "during", "each", "from", "have", "into", "more", "most", "only", "other", "same", "should", "some", "such", "than", "that", "their", "there", "these", "they", "this", "those", "through", "under", "using", "were", "what", "when", "where", "which", "while", "with", "within", "would", "your", "experiment", "result", "results", "test", "tests"}


def _terms(value: object) -> list[str]:
    if not isinstance(value, str):
        return []
    return [word.casefold() for word in re.findall(r"[\w-]{4,}", value, flags=re.UNICODE)
            if word.casefold() not in _STOP and not word.isdecimal()]


def analyze_research_history(goals: list[dict[str, Any]], experiments: list[dict[str, Any]],
                             evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """Return transparent aggregate patterns; never infer causal or semantic quality."""
    goal_by_id = {item.get("id"): item for item in goals}
    by_goal: dict[object, list[dict[str, Any]]] = defaultdict(list)
    for item in experiments:
        by_goal[item.get("goal_id")].append(item)

    statuses = Counter(str(item.get("status", "unknown")) for item in experiments)
    flag_counts: Counter[str] = Counter()
    outcome_terms: Counter[str] = Counter()
    available_links = 0
    unavailable_links = 0
    evidence_case_count = 0
    for item in evidence:
        if not item.get("available"):
            unavailable_links += 1
            continue
        available_links += 1
        summary = item.get("summary") if isinstance(item.get("summary"), dict) else {}
        flag_counts.update(flag for flag in summary.get("quality_flags", []) if isinstance(flag, str))
        evidence_case_count += int(summary.get("selected_case_count", 0) or 0)
    for experiment in experiments:
        outcome_terms.update(set(_terms(experiment.get("outcome", ""))))

    goal_summaries = []
    for goal in goals:
        items = by_goal.get(goal.get("id"), [])
        counts = Counter(str(item.get("status", "unknown")) for item in items)
        goal_summaries.append({
            "goal_id": goal.get("id"), "title": goal.get("title", ""),
            "status": goal.get("status", "unknown"), "experiment_count": len(items),
            "completed_count": counts.get("completed", 0),
            "planned_count": counts.get("planned", 0),
            "running_count": counts.get("running", 0),
            "cancelled_count": counts.get("cancelled", 0),
        })

    recurring_flags = [{"flag": flag, "link_count": count} for flag, count in
                       sorted(flag_counts.items(), key=lambda pair: (-pair[1], pair[0])) if count >= 2][:10]
    recurring_outcomes = [{"term": term, "experiment_count": count} for term, count in
                          sorted(outcome_terms.items(), key=lambda pair: (-pair[1], pair[0])) if count >= 2][:10]
    completed = statuses.get("completed", 0)
    return {
        "method": "descriptive_research_history_v1",
        "sample": {"goal_count": len(goals), "experiment_count": len(experiments),
                   "completed_experiment_count": completed, "evidence_link_count": len(evidence),
                   "available_evidence_link_count": available_links,
                   "unavailable_evidence_link_count": unavailable_links,
                   "selected_case_count_across_links": evidence_case_count},
        "experiment_status_counts": dict(sorted(statuses.items())),
        "goals": goal_summaries,
        "recurring_diagnostic_flags": recurring_flags,
        "recurring_outcome_terms": recurring_outcomes,
        "coverage": {
            "goals_without_experiments": sum(item["experiment_count"] == 0 for item in goal_summaries),
            "experiments_without_outcome": sum(not str(item.get("outcome", "")).strip() for item in experiments),
            "experiments_without_evidence_link": sum(not item.get("has_evidence", False) for item in experiments),
        },
        "interpretation": [
            "All statuses and outcomes are user-entered metadata, not independently verified findings.",
            "Repeated outcome terms are lexical co-occurrences, not sentiment, semantic conclusions, or causal patterns.",
            "Diagnostic flags describe report structure/runtime observations, not reasoning quality or intelligence.",
            "Small, incomplete, or differently selected samples should not be compared as if equivalent.",
            "This endpoint is read-only and makes no recommendations, model calls, or changes to research records.",
        ],
    }
