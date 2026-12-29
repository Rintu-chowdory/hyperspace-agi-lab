"""Read-only, bounded planning using a local Ollama model.

Plans are proposals only. This module never executes commands, edits files,
or performs network actions.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from .client import DEFAULT_MODEL, OllamaClient
from .cli import build_contextual_prompt

MAX_GOAL_CHARS = 4_000
MIN_PLAN_TASKS = 2
MAX_PLAN_TASKS = 4
MAX_FIELD_CHARS = 1_000


class PlanningError(RuntimeError):
    """Raised when a model response cannot be accepted as a safe plan."""


@dataclass(frozen=True)
class PlanTask:
    title: str
    description: str
    success_criteria: str
    requirement_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Plan:
    goal: str
    summary: str
    tasks: tuple[PlanTask, ...]
    assumptions: tuple[str, ...]
    risks: tuple[str, ...]
    model: str
    memory_ids: tuple[int, ...]
    inference_duration_ns: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal": self.goal,
            "summary": self.summary,
            "tasks": [
                {
                    "title": task.title,
                    "description": task.description,
                    "success_criteria": task.success_criteria,
                    "requirement_ids": list(task.requirement_ids),
                }
                for task in self.tasks
            ],
            "assumptions": list(self.assumptions),
            "risks": list(self.risks),
            "model": self.model,
            "memory_ids": list(self.memory_ids),
            "inference_duration_ns": self.inference_duration_ns,
            "execution_performed": False,
        }


def _clean_text(value: Any, field: str, *, max_chars: int = MAX_FIELD_CHARS) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlanningError(f"Plan field '{field}' must be a non-empty string.")
    result = value.strip()
    if len(result) > max_chars:
        raise PlanningError(f"Plan field '{field}' exceeds {max_chars} characters.")
    return result


def _text_list(value: Any, field: str, *, max_items: int = 6) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > max_items:
        raise PlanningError(f"Plan field '{field}' must be a list with at most {max_items} items.")
    return tuple(_clean_text(item, f"{field}[{index}]", max_chars=400) for index, item in enumerate(value))


def _validate_requirement_coverage(tasks: list[PlanTask] | tuple[PlanTask, ...], expected_ids: tuple[str, ...]) -> None:
    allowed = set(expected_ids)
    seen: set[str] = set()
    for index, task in enumerate(tasks, 1):
        if expected_ids and not task.requirement_ids:
            raise PlanningError(f"Task {index} must map to at least one requirement ID.")
        for requirement_id in task.requirement_ids:
            if requirement_id not in allowed:
                raise PlanningError(f"Task {index} contains unknown requirement ID: {requirement_id}")
            if requirement_id in seen:
                raise PlanningError(f"Requirement ID is mapped more than once: {requirement_id}")
            seen.add(requirement_id)
    missing = [item for item in expected_ids if item not in seen]
    if missing:
        raise PlanningError("Plan does not map every requirement ID: " + ", ".join(missing))


def _parse_requirement_ids(value: Any, field: str, expected_ids: tuple[str, ...]) -> tuple[str, ...]:
    if value is None and not expected_ids:
        return ()
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise PlanningError(f"Plan field '{field}' must be a list of requirement IDs.")
    if len(value) != len(set(value)):
        raise PlanningError(f"Plan field '{field}' contains duplicate requirement IDs.")
    return tuple(value)


def _parse_labeled_response(
    response: str, *, goal: str, model: str, memory_ids: list[int] | tuple[int, ...],
    inference_duration_ns: int | None, expected_requirement_ids: tuple[str, ...],
) -> Plan:
    """Parse strict repeated task blocks; incomplete responses are rejected."""
    fields: dict[str, str] = {}
    for line_number, raw_line in enumerate(response.strip().splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        # Normalize cosmetic Markdown wrappers while keeping field validation strict.
        line = re.sub(r"^[-*]\s+", "", line).replace("**", "").replace("__", "")
        match = re.fullmatch(r"(SUMMARY|ASSUMPTIONS|RISKS|TASK_[1-4]|DESCRIPTION_[1-4]|SUCCESS_[1-4]|COVERS_[1-4])[ \t]*:[ \t]*(.*?)[ \t]*", line, re.IGNORECASE)
        if not match:
            raise PlanningError(f"Unexpected content on response line {line_number}; only documented labels are allowed.")
        key = match.group(1).upper()
        if key in fields:
            raise PlanningError(f"Model repeated the {key} field.")
        fields[key] = match.group(2)
    summary_value = fields.get("SUMMARY")
    summary = _clean_text(summary_value, "summary", max_chars=800) if summary_value else f"Two-task proposal for: {goal}"[:800]
    task_indexes = sorted({int(match.group(1)) for key in fields if (match := re.fullmatch(r"TASK_([1-4])", key))})
    if not MIN_PLAN_TASKS <= len(task_indexes) <= MAX_PLAN_TASKS or task_indexes != list(range(1, len(task_indexes) + 1)):
        raise PlanningError(f"Plan must contain {MIN_PLAN_TASKS}-{MAX_PLAN_TASKS} consecutively numbered tasks.")
    tasks: list[PlanTask] = []
    for index in task_indexes:
        title = _clean_text(fields.get(f"TASK_{index}"), f"tasks[{index}].title", max_chars=100)
        description = _clean_text(fields.get(f"DESCRIPTION_{index}"), f"tasks[{index}].description")
        success = _clean_text(fields.get(f"SUCCESS_{index}"), f"tasks[{index}].success_criteria", max_chars=400)
        covers_text = fields.get(f"COVERS_{index}", "")
        if expected_requirement_ids:
            requirement_ids = tuple(re.findall(r"R[1-9][0-9]*", covers_text.upper()))
        else:
            if covers_text.strip().rstrip(".").casefold() not in ("", "none", "n/a"):
                raise PlanningError(f"Task {index} lists requirement IDs but no requirements were supplied.")
            requirement_ids = ()
        tasks.append(PlanTask(title, description, success, requirement_ids))
    titles = [task.title.casefold().strip() for task in tasks]
    if len(titles) != len(set(titles)):
        raise PlanningError("Plan contains duplicate task titles.")
    _validate_requirement_coverage(tasks, expected_requirement_ids)
    assumptions_text = fields.get("ASSUMPTIONS", "none")
    risks_text = fields.get("RISKS", "none")
    assumptions = [] if assumptions_text.casefold().startswith(("none", "no assumption", "n/a", "-")) else [assumptions_text]
    risks = [] if risks_text.casefold().startswith(("none", "no risk", "n/a", "-")) else [risks_text]
    return Plan(
        goal=goal, summary=summary, tasks=tuple(tasks),
        assumptions=_text_list(assumptions, "assumptions"), risks=_text_list(risks, "risks"),
        model=model, memory_ids=tuple(memory_ids), inference_duration_ns=inference_duration_ns,
    )


def parse_plan_response(
    response: str, *, goal: str, model: str,
    memory_ids: list[int] | tuple[int, ...] = (),
    inference_duration_ns: int | None = None,
    expected_requirement_ids: list[str] | tuple[str, ...] = (),
) -> Plan:
    """Parse a strict plan; missing tasks or requirement mappings are errors."""
    expected_ids = tuple(expected_requirement_ids)
    if len(expected_ids) != len(set(expected_ids)):
        raise PlanningError("Expected requirement IDs must be unique.")
    try:
        payload = json.loads(response)
    except (TypeError, json.JSONDecodeError):
        if isinstance(response, str):
            return _parse_labeled_response(
                response, goal=goal, model=model, memory_ids=memory_ids,
                inference_duration_ns=inference_duration_ns, expected_requirement_ids=expected_ids,
            )
        raise PlanningError("The model did not return a supported plan format.")
    if not isinstance(payload, dict):
        raise PlanningError("The model response must be a JSON object.")
    summary = _clean_text(payload.get("summary"), "summary", max_chars=800)
    raw_tasks = payload.get("tasks")
    if not isinstance(raw_tasks, list) or not MIN_PLAN_TASKS <= len(raw_tasks) <= MAX_PLAN_TASKS:
        raise PlanningError(f"Plan must contain between {MIN_PLAN_TASKS} and {MAX_PLAN_TASKS} tasks.")
    tasks: list[PlanTask] = []
    for index, item in enumerate(raw_tasks):
        if not isinstance(item, dict):
            raise PlanningError(f"Task {index + 1} must be a JSON object.")
        requirement_ids = _parse_requirement_ids(item.get("requirement_ids"), f"tasks[{index}].requirement_ids", expected_ids)
        tasks.append(PlanTask(
            title=_clean_text(item.get("title"), f"tasks[{index}].title", max_chars=100),
            description=_clean_text(item.get("description"), f"tasks[{index}].description"),
            success_criteria=_clean_text(item.get("success_criteria"), f"tasks[{index}].success_criteria", max_chars=400),
            requirement_ids=requirement_ids,
        ))
    titles = [task.title.casefold().strip() for task in tasks]
    if len(titles) != len(set(titles)):
        raise PlanningError("Plan contains duplicate task titles.")
    _validate_requirement_coverage(tasks, expected_ids)
    return Plan(
        goal=goal, summary=summary, tasks=tuple(tasks),
        assumptions=_text_list(payload.get("assumptions", []), "assumptions"),
        risks=_text_list(payload.get("risks", []), "risks"),
        model=model, memory_ids=tuple(memory_ids), inference_duration_ns=inference_duration_ns,
    )


class Planner:
    """Create bounded proposals with a local model; never execute a plan."""

    def __init__(self, client: OllamaClient | None = None) -> None:
        self.client = client or OllamaClient()

    def create_plan(
        self, goal: str, *, model: str = DEFAULT_MODEL, max_tokens: int = 128,
        temperature: float = 0.0, memory_ids: list[int] | None = None,
        requirements: list[str] | None = None,
    ) -> Plan:
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("Goal must be a non-empty string.")
        clean_goal = goal.strip()
        if len(clean_goal) > MAX_GOAL_CHARS:
            raise ValueError(f"Goal must be at most {MAX_GOAL_CHARS} characters.")
        selected_ids = memory_ids or []
        selected_requirements = requirements or []
        if not isinstance(selected_requirements, list) or len(selected_requirements) > 10:
            raise ValueError("Requirements must be a list with at most 10 items.")
        clean_requirements = []
        for item in selected_requirements:
            if not isinstance(item, str) or not item.strip() or len(item.strip()) > 120:
                raise ValueError("Each requirement must be a non-empty string of at most 120 characters.")
            clean_requirements.append(item.strip())
        if len(clean_requirements) != len(set(clean_requirements)):
            raise ValueError("Requirements must be unique.")
        requirement_map = {f"R{index}": item for index, item in enumerate(clean_requirements, 1)}
        expected_ids = tuple(requirement_map)
        context, used_ids = build_contextual_prompt(clean_goal, selected_ids)
        requirement_text = "\nREQUIREMENT IDS (map every ID to at least one task; do not invent IDs):\n" + "\n".join(f"{key}: {value}" for key, value in requirement_map.items()) if requirement_map else ""
        midpoint = (len(expected_ids) + 1) // 2
        task1_coverage = ",".join(expected_ids[:midpoint]) or "none"
        task2_coverage = ",".join(expected_ids[midpoint:]) or "none"
        prompt = (
            "Return ONLY these 8 labeled lines. No Markdown, bullets, or explanation. "
            "Keep task fields under 8 words. Success must name a real check or artifact.\n"
            "TASK_1: action title\nDESCRIPTION_1: one concrete action\n"
            "SUCCESS_1: observable test or artifact\nCOVERS_1: " + task1_coverage + "\n"
            "TASK_2: different action title\nDESCRIPTION_2: one concrete action\n"
            "SUCCESS_2: observable test or artifact\nCOVERS_2: " + task2_coverage + "\n"
            "Copy both COVERS values exactly. Do not write 'none' when IDs are shown. "
            "No duplicate tasks, commands, or claims of completed work. Plan only.\n"
            "GOAL: " + context + requirement_text
        )
        result = self.client.generate(
            prompt=prompt, model=model, max_tokens=max_tokens, temperature=temperature,
            num_ctx=768, num_batch=64, num_thread=2,
        )
        try:
            return parse_plan_response(
                result.response, goal=clean_goal, model=result.model, memory_ids=used_ids,
                inference_duration_ns=result.total_duration_ns, expected_requirement_ids=expected_ids,
            )
        except PlanningError as exc:
            # Keep a bounded local diagnostic excerpt so malformed small-model
            # output can be investigated without logging an entire prompt/response.
            exc.response_excerpt = result.response[:1200]
            exc.inference_duration_ns = result.total_duration_ns
            raise
