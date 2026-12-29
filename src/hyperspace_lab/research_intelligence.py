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


def recommend_research_priorities(goals: list[dict[str, Any]], experiments: list[dict[str, Any]],
                                  evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """Rank bounded, explainable next-step suggestions; never perform the suggested action."""
    experiments_by_goal: dict[object, list[dict[str, Any]]] = defaultdict(list)
    evidence_by_experiment: dict[object, list[dict[str, Any]]] = defaultdict(list)
    for experiment in experiments:
        experiments_by_goal[experiment.get("goal_id")].append(experiment)
    for item in evidence:
        evidence_by_experiment[item.get("experiment_id")].append(item)

    recommendations: list[dict[str, Any]] = []

    def add(kind: str, score: int, title: str, action: str, reasons: list[str],
            goal: dict[str, Any], experiment_ids: list[int] | None = None,
            evidence_refs: list[dict[str, Any]] | None = None,
            components: dict[str, int] | None = None) -> None:
        recommendations.append({
            "id": f"{kind}:goal-{goal.get('id')}:" + ("-".join(str(x) for x in (experiment_ids or [])) or "none")
                  + ":" + (re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")[:40] or "item"),
            "kind": kind, "priority_score": max(0, min(100, score)),
            "priority_label": "high" if score >= 70 else "medium" if score >= 40 else "low",
            "title": title, "suggested_next_step": action,
            "goal": {"id": goal.get("id"), "title": goal.get("title", "")},
            "experiment_ids": experiment_ids or [], "evidence_refs": evidence_refs or [],
            "score_components": components or {}, "reasons": reasons,
            "approval_required": True, "automatic_action": False,
        })

    for goal in goals:
        if goal.get("status") in {"paused", "completed", "archived"}:
            continue
        items = experiments_by_goal.get(goal.get("id"), [])
        if not items:
            add("baseline_experiment_gap", 75, "Establish a first experiment",
                "Draft a small, measurable baseline experiment for this goal.",
                ["This active goal has no recorded experiments.",
                 "A baseline would create an initial, reviewable point of comparison."], goal,
                components={"active_goal": 25, "no_experiments": 50})
            continue

        missing_evidence = [item for item in items if item.get("status") == "completed"
                            and not evidence_by_experiment.get(item.get("id"))]
        if missing_evidence:
            ids = [int(item["id"]) for item in missing_evidence]
            add("completed_without_evidence", 68, "Attach evidence to completed experiments",
                "Review available local evaluation reports and link only the cases that genuinely support these outcomes.",
                [f"{len(ids)} completed experiment(s) have no linked evaluation evidence.",
                 "Without linked evidence, the recorded outcome cannot be checked against the selected local report cases."],
                goal, ids, components={"completed_without_evidence": 45, "evidence_traceability_gap": 23})

        no_outcome = [item for item in items if item.get("status") == "completed"
                      and not str(item.get("outcome", "")).strip()]
        if no_outcome:
            ids = [int(item["id"]) for item in no_outcome]
            add("completed_without_outcome", 62, "Record completed experiment outcomes",
                "Write a concise observed outcome, including what was measured and any unresolved uncertainty.",
                [f"{len(ids)} completed experiment(s) have an empty outcome field.",
                 "An explicit outcome makes later comparisons more interpretable."], goal, ids,
                components={"completed_without_outcome": 42, "record_completeness_gap": 20})

        unavailable = [item for experiment in items for item in evidence_by_experiment.get(experiment.get("id"), [])
                       if not item.get("available")]
        if unavailable:
            ids = sorted({int(item["experiment_id"]) for item in unavailable})
            refs = [{"experiment_id": item["experiment_id"], "report_id": item.get("report_id", "")} for item in unavailable]
            add("unavailable_evidence", 58, "Verify unavailable evidence links",
                "Check whether the original local evaluation reports still exist; relink only if the correct report is available.",
                [f"{len(unavailable)} linked evaluation report(s) could not currently be read.",
                 "Unavailable files are not treated as negative results."], goal, ids, refs,
                components={"unavailable_evidence_links": 38, "verification_needed": 20})

        flag_to_links: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for experiment in items:
            for item in evidence_by_experiment.get(experiment.get("id"), []):
                if item.get("available"):
                    summary = item.get("summary") if isinstance(item.get("summary"), dict) else {}
                    for flag in set(x for x in summary.get("quality_flags", []) if isinstance(x, str)):
                        flag_to_links[flag].append(item)
        recurring = [(flag, links) for flag, links in flag_to_links.items() if len(links) >= 2]
        for flag, links in sorted(recurring, key=lambda pair: (-len(pair[1]), pair[0]))[:3]:
            ids = sorted({int(item["experiment_id"]) for item in links})
            refs = [{"experiment_id": item["experiment_id"], "report_id": item.get("report_id", ""), "flag": flag}
                    for item in links]
            add("recurring_diagnostic_flag", 55, f"Investigate recurring diagnostic flag: {flag}",
                "Inspect the underlying cases and determine whether the flag reflects a reproducible issue before changing the method.",
                [f"The diagnostic flag '{flag}' appears in {len(links)} available evidence links.",
                 "This is a repeated structural/runtime signal, not proof of a reasoning weakness or shared cause."],
                goal, ids, refs,
                components={"recurrence_signal": 35, "multiple_evidence_links": 20})

    recommendations.sort(key=lambda item: (-item["priority_score"], item["goal"]["id"], item["kind"], item["id"]))
    return {
        "method": "explainable_rule_priority_v1",
        "sample": {"goal_count": len(goals), "experiment_count": len(experiments),
                   "evidence_link_count": len(evidence), "recommendation_count": len(recommendations)},
        "recommendations": recommendations[:30],
        "scoring": {
            "scale": "0-100 heuristic priority points; not probability or expected success",
            "rules": {
                "baseline_experiment_gap": {"active_goal": 25, "no_experiments": 50},
                "completed_without_evidence": {"completed_without_evidence": 45, "evidence_traceability_gap": 23},
                "completed_without_outcome": {"completed_without_outcome": 42, "record_completeness_gap": 20},
                "unavailable_evidence": {"unavailable_evidence_links": 38, "verification_needed": 20},
                "recurring_diagnostic_flag": {"recurrence_signal": 35, "multiple_evidence_links": 20},
            },
            "ranking": "Descending score, then goal ID, recommendation kind, and stable ID.",
        },
        "limitations": [
            "Recommendations are deterministic heuristics from explicitly recorded metadata and linked report diagnostics.",
            "Priority scores are rule weights, not probabilities, confidence, utility, or evidence that a suggested action will succeed.",
            "User-entered statuses and outcomes are not independently verified; missing evidence is a coverage gap, not a negative result.",
            "Recurring diagnostic flags are structural/runtime observations, not semantic reasoning assessments or causal explanations.",
            "Recommendations do not use browser-local human reviews because those remain on the user's device.",
            "No recommendation is registered or executed automatically; the user must review and separately approve any change.",
        ],
    }
