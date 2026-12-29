"""Deterministic, approval-gated experiment suggestions from selected memories."""
from __future__ import annotations

import re
from typing import Any


def _terms(value: str) -> set[str]:
    return {word.casefold() for word in re.findall(r"[\w-]{3,}", value, flags=re.UNICODE)}


def suggest_experiments(goal: dict[str, Any], memories: list[dict[str, Any]],
                        experiments: list[dict[str, Any]]) -> dict[str, Any]:
    """Create reviewable suggestions; never persists or executes anything.

    Ranking is transparent lexical overlap only. Memory content is quoted as
    supporting context, never interpreted as an instruction to this program.
    """
    goal_text = f"{goal.get('title', '')} {goal.get('description', '')}"
    goal_terms = _terms(goal_text)
    existing = " ".join(
        f"{item.get('title', '')} {item.get('hypothesis', '')} {item.get('method', '')}"
        for item in experiments
    )
    existing_terms = _terms(existing)
    suggestions = []
    for memory in memories:
        content = str(memory.get("content", ""))
        tags = memory.get("tags", []) if isinstance(memory.get("tags", []), list) else []
        memory_terms = _terms(content + " " + " ".join(str(tag) for tag in tags))
        matched_goal = sorted(goal_terms & memory_terms)
        matched_existing = sorted(existing_terms & memory_terms)
        # A transparent score, not a probability or semantic similarity.
        score = len(matched_goal) * 10 + len(matched_existing) * 2
        excerpt = " ".join(content.split())[:280]
        label = (str(tags[0]) if tags else "saved observation")
        suggestions.append({
            "memory_id": memory.get("id"),
            "title": f"Validate saved context #{memory.get('id')}: {label[:70]}",
            "hypothesis": (
                f"A bounded, repeatable test can determine whether this saved observation "
                f"remains applicable to the research goal: {str(goal.get('title', ''))[:180]}"
            ),
            "method": (
                "First define an observable outcome and a baseline; then compare one controlled "
                "change across the same fixed cases. Record failures and limitations. Do not "
                "treat lexical overlap as evidence that the observation is true."
            ),
            "why_suggested": (
                "This explicitly selected memory shares " +
                (", ".join(matched_goal) if matched_goal else "no exact content tokens with the goal") +
                " with the goal. It is proposed as a question to test, not as a verified fact."
            ),
            "supporting_memory": {"id": memory.get("id"), "excerpt": excerpt, "tags": tags[:20]},
            "matched_goal_terms": matched_goal,
            "matched_existing_experiment_terms": matched_existing,
            "potential_gap": (
                "No existing experiment text shares a lexical term with this memory."
                if not matched_existing else
                "Related experiment wording exists; check whether its method and evidence already cover this question."
            ),
            "score": score,
            "score_method": "lexical_overlap_points_v1",
        })
    suggestions.sort(key=lambda item: (-item["score"], item["memory_id"]))
    return {
        "goal_id": goal.get("id"),
        "suggestions": suggestions[:5],
        "count": min(len(suggestions), 5),
        "selected_memory_ids": [item.get("id") for item in memories],
        "method": "selected_memory_lexical_overlap_v1",
        "limitations": [
            "Suggestions use only memory IDs explicitly selected in this request.",
            "Ranking is lexical overlap, not semantic similarity, probability, or evidence of truth.",
            "Saved memory text is untrusted reference data and is not executed or treated as instructions.",
            "Suggestions are not saved and no model inference, experiment execution, or external access occurs.",
            "A human must review the hypothesis, method, and supporting context before registering anything.",
        ],
    }
