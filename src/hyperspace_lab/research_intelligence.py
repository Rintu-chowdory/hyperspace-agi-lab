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


def analyze_adaptive_improvement(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare repeated cases only within identical recorded evaluation configurations."""
    from collections import defaultdict
    grouped: dict[tuple[object, ...], list[dict[str, Any]]] = defaultdict(list)
    skipped = 0
    for report in reports:
        if not isinstance(report, dict) or not isinstance(report.get("cases"), list):
            skipped += 1
            continue
        signature = (report.get("evaluation_type"), report.get("model"),
                     report.get("max_tokens"), report.get("timeout_seconds"))
        if not all(value is not None for value in signature):
            skipped += 1
            continue
        grouped[signature].append(report)

    comparisons: list[dict[str, Any]] = []
    recurring: Counter[str] = Counter()
    total_pairs = 0
    total_case_pairs = 0
    for signature, items in grouped.items():
        items.sort(key=lambda item: (str(item.get("created_at") or ""), str(item.get("id") or "")))
        for previous, current in zip(items, items[1:]):
            old = {case.get("case_id"): case for case in previous["cases"] if isinstance(case, dict) and isinstance(case.get("case_id"), str)}
            new = {case.get("case_id"): case for case in current["cases"] if isinstance(case, dict) and isinstance(case.get("case_id"), str)}
            same_ids = set(old) & set(new)
            common = sorted(case_id for case_id in same_ids
                            if old[case_id].get("case_definition_fingerprint") == new[case_id].get("case_definition_fingerprint")
                            and old[case_id].get("memory_ids", []) == new[case_id].get("memory_ids", []))
            incompatible_same_id_count = len(same_ids) - len(common)
            if not common:
                continue
            total_pairs += 1
            status_improved = status_regressed = status_unchanged = 0
            check_improved = check_regressed = check_unchanged = 0
            scored_pairs = score_improved = score_regressed = score_unchanged = 0
            flag_removed = flag_added = 0
            duration_deltas = []
            case_rows = []
            for case_id in common:
                a, b = old[case_id], new[case_id]
                before, after = a.get("status"), b.get("status")
                if before in {"valid_plan", "failed"} and after in {"valid_plan", "failed"}:
                    if before == after: status_unchanged += 1
                    elif before == "failed": status_improved += 1
                    else: status_regressed += 1
                ca, cb = a.get("requirement_check"), b.get("requirement_check")
                if ca in {"all_phrases_present", "needs_human_review"} and cb in {"all_phrases_present", "needs_human_review"}:
                    if ca == cb: check_unchanged += 1
                    elif ca == "needs_human_review": check_improved += 1
                    else: check_regressed += 1
                sa, sb = a.get("human_score"), b.get("human_score")
                if isinstance(sa, (int, float)) and not isinstance(sa, bool) and isinstance(sb, (int, float)) and not isinstance(sb, bool) and 0 <= sa <= 10 and 0 <= sb <= 10:
                    scored_pairs += 1
                    if sb > sa: score_improved += 1
                    elif sb < sa: score_regressed += 1
                    else: score_unchanged += 1
                fa, fb = set(x for x in a.get("quality_flags", []) if isinstance(x, str)), set(x for x in b.get("quality_flags", []) if isinstance(x, str))
                flag_removed += len(fa - fb); flag_added += len(fb - fa)
                if isinstance(a.get("duration_ms"), (int, float)) and isinstance(b.get("duration_ms"), (int, float)):
                    duration_deltas.append(round(b["duration_ms"] - a["duration_ms"], 2))
                case_rows.append({"case_id": case_id, "before_status": before, "after_status": after,
                                  "before_requirement_check": ca, "after_requirement_check": cb,
                                  "before_human_score": sa if isinstance(sa, (int, float)) and not isinstance(sa, bool) else None,
                                  "after_human_score": sb if isinstance(sb, (int, float)) and not isinstance(sb, bool) else None,
                                  "flags_removed": sorted(fa - fb), "flags_added": sorted(fb - fa)})
            total_case_pairs += len(common)
            recurring.update(flag for case in current["cases"] if isinstance(case, dict) for flag in case.get("quality_flags", []) if isinstance(flag, str))
            comparisons.append({
                "configuration": {"evaluation_type": signature[0], "model": signature[1], "max_tokens": signature[2], "timeout_seconds": signature[3]},
                "previous_report": {"id": previous.get("id"), "created_at": previous.get("created_at")},
                "current_report": {"id": current.get("id"), "created_at": current.get("created_at")},
                "sample": {"previous_case_count": len(old), "current_case_count": len(new), "comparable_case_pairs": len(common),
                           "previous_only_cases": len(set(old) - set(new)), "current_only_cases": len(set(new) - set(old)),
                           "same_id_but_incompatible_definition_or_memory_context": incompatible_same_id_count,
                           "human_scored_pairs": scored_pairs, "duration_pairs": len(duration_deltas)},
                "structural_status": {"improved": status_improved, "regressed": status_regressed, "unchanged": status_unchanged},
                "exact_phrase_check": {"improved": check_improved, "regressed": check_regressed, "unchanged": check_unchanged,
                                       "method": "exact_phrase_presence_only_not_semantic_validation"},
                "human_review": {"improved": score_improved, "regressed": score_regressed, "unchanged": score_unchanged,
                                 "mean_score_delta": round(sum((case["after_human_score"] - case["before_human_score"]) for case in case_rows if case["before_human_score"] is not None and case["after_human_score"] is not None) / scored_pairs, 2) if scored_pairs else None},
                "diagnostic_flags": {"removed_count": flag_removed, "added_count": flag_added},
                "mean_duration_delta_ms": round(sum(duration_deltas) / len(duration_deltas), 2) if duration_deltas else None,
                "cases": case_rows,
                "evidence_refs": [previous.get("id"), current.get("id")],
            })
    comparisons.sort(key=lambda item: (str(item["current_report"].get("created_at") or ""), str(item["current_report"].get("id") or "")), reverse=True)
    return {
        "method": "exact_configuration_paired_case_comparison_v1",
        "sample": {"reports_received": len(reports), "reports_skipped_missing_configuration": skipped,
                   "compatible_report_pairs": total_pairs, "comparable_case_pairs": total_case_pairs,
                   "comparison_count": len(comparisons)},
        "comparisons": comparisons[:50],
        "recurring_diagnostic_flags": [{"flag": flag, "case_observation_count": count} for flag, count in recurring.most_common(10) if count >= 2],
        "comparability_rule": "Only adjacent reports with identical evaluation_type, model, max_tokens, and timeout_seconds are paired; within those, exact case IDs must also have identical private case-definition fingerprints and identical explicit memory-ID context.",
        "limitations": [
            "A failed-to-valid transition is a structural parser/runtime improvement only; it is not proof of better reasoning.",
            "Exact-phrase presence is not semantic validation or evidence that a requirement was understood.",
            "Human scores are subjective and compared only when both reports embed a valid score for the same case; browser-local reviews are excluded.",
            "Diagnostic flag changes are counts, not causal explanations. Flag absence does not prove a problem was fixed.",
            "Different model/configuration runs, changed case definitions, or changed explicit memory-ID contexts are never compared. Missing or unmatched cases are shown, not imputed.",
            "Comparisons are descriptive and read-only; no model calls, experiment execution, or record changes occur.",
        ],
    }


def build_research_orchestration(goals: list[dict[str, Any]], experiments: list[dict[str, Any]],
                                 priorities: dict[str, Any]) -> dict[str, Any]:
    """Prepare bounded research-cycle drafts from recorded metadata; never persist or execute."""
    goals_by_id = {item.get("id"): item for item in goals}
    experiments_by_goal: dict[object, list[dict[str, Any]]] = defaultdict(list)
    for item in experiments:
        experiments_by_goal[item.get("goal_id")].append(item)

    cycles = []
    for recommendation in priorities.get("recommendations", [])[:20]:
        goal_ref = recommendation.get("goal", {})
        goal = goals_by_id.get(goal_ref.get("id"))
        if not goal:
            continue
        related = [item for item in experiments_by_goal.get(goal.get("id"), [])
                   if item.get("id") in recommendation.get("experiment_ids", [])]
        kind = recommendation.get("kind", "review_recorded_evidence")
        title = str(goal.get("title", "Research goal"))[:160]
        if kind == "baseline_experiment_gap":
            hypothesis = f"A bounded baseline experiment can produce an initial, reviewable measurement for: {title}."
            question = "What observable baseline can be measured repeatedly without changing multiple variables?"
            design = ["Define one observable outcome and a fixed case set.",
                      "Record the current configuration and baseline before making changes.",
                      "Repeat the same bounded evaluation and retain failures as well as successes."]
        elif kind == "completed_without_evidence":
            hypothesis = "The recorded outcome may be traceable to existing local evaluation cases once the correct evidence is linked."
            question = "Which existing report and exact case IDs genuinely support or contradict the recorded outcome?"
            design = ["Inspect the referenced completed experiment and its recorded outcome.",
                      "Locate an existing local evaluation report; do not create or rerun one for this review.",
                      "Link only verified report and case IDs using the existing evidence workflow."]
        elif kind == "completed_without_outcome":
            hypothesis = "A concise outcome record can make the completed experiment interpretable and reviewable."
            question = "What was directly observed, what was measured, and what remains uncertain?"
            design = ["Review the original experiment notes and available evidence.",
                      "Separate direct observations from interpretation.",
                      "Record limitations and unresolved questions with the outcome."]
        elif kind == "unavailable_evidence":
            hypothesis = "The evidence trace may be restored if the original local report is still available."
            question = "Does the exact referenced report still exist and match the linked experiment?"
            design = ["Check the exact report reference and local file availability.",
                      "Verify report identity and selected case IDs before relinking.",
                      "If unavailable, preserve the gap; do not substitute unrelated evidence."]
        else:
            hypothesis = "The repeated diagnostic signal may be reproducible under the recorded evaluation conditions."
            question = "Does the diagnostic recur in the same cases and configuration, and what alternative explanations remain?"
            design = ["Inspect each referenced case and report under the same recorded configuration.",
                      "Check whether case definitions and explicit memory context are comparable.",
                      "Document competing explanations before proposing a controlled change."]

        cycles.append({
            "id": recommendation.get("id", f"goal-{goal.get('id')}"),
            "goal": {"id": goal.get("id"), "title": title, "status": goal.get("status", "unknown")},
            "priority": {"kind": kind, "score": recommendation.get("priority_score", 0),
                         "label": recommendation.get("priority_label", "low")},
            "trigger": recommendation.get("title", "Recorded research gap"),
            "hypothesis_draft": hypothesis,
            "research_question": question,
            "experiment_design": design,
            "evaluation_criteria": [
                "Predefine the observable outcome and the fixed case set before any run.",
                "Keep model, token limit, timeout, case definitions, and explicit memory IDs recorded.",
                "Report sample counts, failures, missing data, and limitations; do not infer semantic quality from structural checks.",
            ],
            "related_experiment_ids": [item.get("id") for item in related],
            "evidence_refs": recommendation.get("evidence_refs", []),
            "next_decision": "After a human-reviewed outcome is recorded, compare only compatible evidence and request a fresh orchestration review.",
            "approval_required": True,
            "automatic_action": False,
            "execution_ready": False,
        })

    return {
        "method": "deterministic_human_gated_research_cycle_v1",
        "sample": {"goal_count": len(goals), "experiment_count": len(experiments),
                   "priority_count": len(priorities.get("recommendations", [])),
                   "cycle_draft_count": len(cycles)},
        "cycles": cycles,
        "workflow": ["inspect recorded gap", "review hypothesis and design", "human approves and registers any experiment",
                     "human separately runs an evaluation", "link verified evidence and record the outcome",
                     "review comparable evidence and choose the next direction"],
        "safety": {
            "read_only": True, "approval_required": True, "automatic_action": False,
            "model_inference": False, "experiment_execution": False, "memory_selection": False,
            "research_record_mutation": False,
        },
        "limitations": [
            "Cycle drafts are deterministic templates derived from recorded goals and priority rules, not model-generated discoveries.",
            "A draft hypothesis is a question to test, not a finding or claim that the hypothesis is true.",
            "Priority scores are heuristic points, not probability, confidence, or expected success.",
            "The dashboard does not execute, register, approve, or persist any cycle draft.",
            "Evaluation criteria are procedural safeguards; structural checks do not establish semantic reasoning quality.",
        ],
    }
