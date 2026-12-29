"""Loopback-only HTTP API for read-only project data and planner proposals."""
from __future__ import annotations

import json
import hashlib
import math
import mimetypes
import re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlsplit

from .client import DEFAULT_MODEL, OllamaClient, OllamaError
from .memory import MemoryErrorBase, MemoryStore
from .planner import Planner, PlanningError
from .research import ResearchConflict, ResearchError, ResearchStore
from .suggestions import suggest_experiments
from .research_intelligence import analyze_research_history, recommend_research_priorities, analyze_adaptive_improvement, build_research_orchestration

MAX_REQUEST_BYTES = 16 * 1024
MAX_SEARCH_CHARS = 120
MAX_EVALUATION_REPORT_BYTES = 2 * 1024 * 1024
EVALUATION_ID_PATTERN = re.compile(r"evaluation_[0-9]{8}T[0-9]{6}Z\Z")
DEFAULT_EVALUATION_DIR = Path(__file__).resolve().parents[2] / "experiments" / "results"
DEFAULT_WEB_DIR = Path(__file__).resolve().parents[2] / "web"
MAX_STATIC_FILE_BYTES = 1024 * 1024


class APIRequestError(ValueError):
    """Raised when an HTTP request is outside the documented API contract."""


def _json_object(raw: bytes) -> dict[str, Any]:
    if len(raw) > MAX_REQUEST_BYTES:
        raise APIRequestError("Request body is too large.")

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise APIRequestError("Duplicate JSON object keys are not allowed.")
            result[key] = value
        return result

    def reject_non_finite(_value: str) -> None:
        raise APIRequestError("Non-finite JSON numbers are not allowed.")

    try:
        payload = json.loads(
            raw.decode("utf-8"), object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_non_finite,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise APIRequestError("Request body must be valid UTF-8 JSON.") from exc
    if not isinstance(payload, dict):
        raise APIRequestError("Request body must be a JSON object.")
    return payload


def make_handler(
    memory_store: MemoryStore | None = None,
    planner_factory: Callable[[float], Planner] | None = None,
    evaluation_dir: str | Path | None = None,
    web_dir: str | Path | None = None,
    research_store: ResearchStore | None = None,
) -> type[BaseHTTPRequestHandler]:
    store = memory_store or MemoryStore()
    research = research_store or ResearchStore(store.db_path)

    def default_planner_factory(timeout: float) -> Planner:
        return Planner(OllamaClient(timeout_seconds=timeout))

    create_planner = planner_factory or default_planner_factory
    reports_dir = Path(evaluation_dir) if evaluation_dir is not None else DEFAULT_EVALUATION_DIR
    static_dir = Path(web_dir) if web_dir is not None else DEFAULT_WEB_DIR

    class Handler(BaseHTTPRequestHandler):
        server_version = "HyperspaceLabAPI/0.1"

        def log_message(self, _format: str, *args: object) -> None:
            # Avoid writing request content or memory data to terminal logs.
            return

        def _error(self, status: int, code: str, message: str, **details: Any) -> None:
            error: dict[str, Any] = {"code": code, "message": message}
            error.update(details)
            self._send(status, {"error": error})

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            labels = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 414: "uri_too_long", 501: "not_implemented", 505: "http_version_not_supported"}
            self._error(code, labels.get(code, "http_error"), message or "The HTTP request could not be processed.")

        def _send(self, status: int, payload: dict[str, Any]) -> None:
            encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(encoded)

        def _read_body(self) -> dict[str, Any]:
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                raise APIRequestError("Content-Type must be application/json.")
            raw_length = self.headers.get("Content-Length", "")
            if not raw_length.isdigit():
                raise APIRequestError("A valid Content-Length header is required.")
            length = int(raw_length)
            if length > MAX_REQUEST_BYTES:
                raise APIRequestError("Request body is too large.")
            return _json_object(self.rfile.read(length))

        def _evaluation_summary(self, report_id: str) -> dict[str, Any] | None:
            if not EVALUATION_ID_PATTERN.fullmatch(report_id):
                return None
            try:
                if reports_dir.is_symlink() or not reports_dir.is_dir():
                    return None
                root = reports_dir.resolve(strict=True)
                candidate = reports_dir / f"{report_id}.json"
                if candidate.is_symlink() or not candidate.is_file():
                    return None
                resolved = candidate.resolve(strict=True)
                if resolved.parent != root or resolved.stat().st_size > MAX_EVALUATION_REPORT_BYTES:
                    return None
                payload = json.loads(resolved.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return None
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                return None
            if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
                return None
            summary = payload.get("summary")
            if not isinstance(summary, dict):
                return None
            safe_cases = []
            for item in payload["results"]:
                if not isinstance(item, dict):
                    continue
                metrics = item.get("metrics") if isinstance(item.get("metrics"), dict) else {}
                review = item.get("human_review") if isinstance(item.get("human_review"), dict) else {}
                check = item.get("requirement_check") if isinstance(item.get("requirement_check"), dict) else {}
                diagnostics = item.get("quality_diagnostics") if isinstance(item.get("quality_diagnostics"), dict) else {}
                case_id = item.get("case_id")
                if not isinstance(case_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", case_id):
                    case_id = "unknown"
                duration_ns = metrics.get("wall_duration_ns", 0)
                case_definition = {"goal": item.get("goal"), "expected_properties": item.get("expected_properties", [])}
                definition_fingerprint = hashlib.sha256(json.dumps(case_definition, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
                raw_memory_ids = metrics.get("memory_ids", [])
                safe_memory_ids = sorted(set(x for x in raw_memory_ids if isinstance(x, int) and not isinstance(x, bool) and x > 0)) if isinstance(raw_memory_ids, list) else []
                safe_cases.append({
                    "case_id": case_id,
                    "status": item.get("status") if item.get("status") in ("valid_plan", "failed") else "unknown",
                    "duration_ms": round(duration_ns / 1_000_000, 2) if isinstance(duration_ns, (int, float)) and not isinstance(duration_ns, bool) and duration_ns >= 0 else None,
                    "requirement_check": check.get("status") if check.get("status") in ("all_phrases_present", "needs_human_review") else "unavailable",
                    "quality_flags": [flag for flag in diagnostics.get("flags", []) if isinstance(flag, str)][:20] if isinstance(diagnostics.get("flags", []), list) else [],
                    "human_scored": review.get("scored") is True,
                    "human_score": review.get("score_0_to_10") if isinstance(review.get("score_0_to_10"), (int, float)) and not isinstance(review.get("score_0_to_10"), bool) and 0 <= review.get("score_0_to_10") <= 10 else None,
                    "case_definition_fingerprint": definition_fingerprint,
                    "memory_ids": safe_memory_ids,
                })
            return {
                "id": report_id,
                "created_at": payload.get("created_at") if isinstance(payload.get("created_at"), str) else None,
                "evaluation_type": payload.get("evaluation_type") if isinstance(payload.get("evaluation_type"), str) else "unknown",
                "model": payload.get("model") if isinstance(payload.get("model"), str) else "unknown",
                "max_tokens": payload.get("max_tokens") if isinstance(payload.get("max_tokens"), int) and not isinstance(payload.get("max_tokens"), bool) else None,
                "timeout_seconds": payload.get("timeout_seconds") if isinstance(payload.get("timeout_seconds"), (int, float)) and not isinstance(payload.get("timeout_seconds"), bool) else None,
                "summary": {
                    "total_cases": summary.get("total_cases", len(safe_cases)),
                    "valid_plans": summary.get("valid_plans", 0),
                    "failed_cases": summary.get("failed_cases", 0),
                    "human_scored_cases": summary.get("human_scored_cases", 0),
                },
                "execution_performed": payload.get("execution_performed") is True,
                "cases": safe_cases,
                "redacted": True,
            }

        def _serve_static(self, request_path: str) -> bool:
            """Serve only the dashboard entry point and its local assets."""
            decoded = unquote(request_path)
            if decoded == "/":
                relative = "index.html"
            elif decoded.startswith("/assets/"):
                relative = "assets/" + decoded.removeprefix("/assets/")
            else:
                return False
            try:
                root = static_dir.resolve(strict=True)
                candidate = static_dir / relative
                if candidate.is_symlink() or not candidate.is_file():
                    return False
                resolved = candidate.resolve(strict=True)
                if root not in resolved.parents or resolved.stat().st_size > MAX_STATIC_FILE_BYTES:
                    return False
                body = resolved.read_bytes()
            except (OSError, RuntimeError):
                return False
            content_type = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
            if content_type not in ("text/html", "text/css", "text/javascript", "application/javascript"):
                return False
            self.send_response(200)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)
            return True

        def do_GET(self) -> None:  # noqa: N802 - stdlib handler contract
            parsed = urlsplit(self.path)
            if parsed.path == "/" or parsed.path.startswith("/assets/"):
                if self._serve_static(parsed.path):
                    return
                self._error(404, "not_found", "Dashboard asset not found.")
                return
            if parsed.path == "/health":
                self._send(200, {"status": "ok", "service": "hyperspace-agi-lab-api"})
                return
            if parsed.path == "/api/status":
                self._send(200, {
                    "project": "hyperspace-agi-lab",
                    "api_version": "0.1",
                    "access": "loopback-only",
                    "planner_execution": False,
                })
                return
            if parsed.path == "/api/memories/search":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if set(params) - {"q", "limit"} or any(len(values) != 1 for values in params.values()):
                        raise ValueError("Only one q and one limit query parameter are supported.")
                    query = params.get("q", [""])[0]
                    if not query:
                        raise ValueError("A non-empty q search parameter is required.")
                    limit = int(params.get("limit", ["50"])[0])
                    if not 1 <= limit <= 100:
                        raise ValueError("limit must be between 1 and 100.")
                    if len(query) > MAX_SEARCH_CHARS:
                        raise ValueError("Search query is too long.")
                    results = store.search_diagnostics(query, limit=limit)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, {
                    "query": query, "items": results, "count": len(results),
                    "ranking": "lexical_heuristic_v1",
                    "score_note": "Heuristic relevance points, not probabilities or semantic similarity.",
                    "memory_injection": False,
                })
                return
            if parsed.path == "/api/memories":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if set(params) - {"limit", "offset", "q"}:
                        raise ValueError("Only limit, offset, and q query parameters are supported.")
                    if any(len(values) != 1 for values in params.values()):
                        raise ValueError("Duplicate query parameters are not allowed.")
                    limit = int(params.get("limit", ["50"])[0])
                    offset = int(params.get("offset", ["0"])[0])
                    if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
                        raise ValueError("limit must be 1..100 and offset must be 0..10000.")
                    query_values = params.get("q", [])
                    if len(query_values) > 1:
                        raise ValueError("Only one search query is allowed.")
                    if query_values and query_values[0]:
                        query = query_values[0]
                        if len(query) > MAX_SEARCH_CHARS:
                            raise ValueError("Search query is too long.")
                        entries = store.search(query, limit=limit)
                    else:
                        entries = store.list_entries(limit=limit, offset=offset)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, {"items": [entry.to_dict() for entry in entries], "count": len(entries), "limit": limit, "offset": offset})
                return
            if parsed.path == "/api/research/orchestration":
                params = parse_qs(parsed.query, keep_blank_values=True)
                if params or parsed.query:
                    self._error(400, "invalid_query", "The research orchestration endpoint does not accept query parameters.")
                    return
                try:
                    goals = research.list_goals(limit=100)
                    experiments = research.list_experiments(limit=100)
                    evidence = []
                    for experiment in experiments:
                        for link in research.list_evidence(int(experiment["id"])):
                            report = self._evaluation_summary(str(link["report_id"]))
                            if report is None:
                                evidence.append({"available": False, "experiment_id": experiment["id"],
                                                 "report_id": link["report_id"]})
                                continue
                            selected_ids = set(link["case_ids"])
                            selected = [case for case in report["cases"] if case["case_id"] in selected_ids]
                            evidence.append({"available": True, "experiment_id": experiment["id"],
                                             "report_id": link["report_id"], "summary": {
                                "quality_flags": sorted({flag for case in selected for flag in case["quality_flags"]}),
                            }})
                    priorities = recommend_research_priorities(goals, experiments, evidence)
                    result = build_research_orchestration(goals, experiments, priorities)
                    result["decisions"] = research.list_cycle_decisions(100)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, result)
                return
            if parsed.path == "/api/research/priorities":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if params or parsed.query:
                        raise ValueError("The research priorities endpoint does not accept query parameters.")
                    goals = research.list_goals(limit=100)
                    experiments = research.list_experiments(limit=100)
                    evidence = []
                    for experiment in experiments:
                        links = research.list_evidence(int(experiment["id"]))
                        for link in links:
                            report = self._evaluation_summary(str(link["report_id"]))
                            if report is None:
                                evidence.append({"available": False, "experiment_id": experiment["id"],
                                                 "report_id": link["report_id"]})
                                continue
                            selected_ids = set(link["case_ids"])
                            selected = [case for case in report["cases"] if case["case_id"] in selected_ids]
                            evidence.append({"available": True, "experiment_id": experiment["id"],
                                             "report_id": link["report_id"], "summary": {
                                "quality_flags": sorted({flag for case in selected for flag in case["quality_flags"]}),
                            }})
                    result = recommend_research_priorities(goals, experiments, evidence)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, result)
                return
            if parsed.path == "/api/research/improvement":
                params = parse_qs(parsed.query, keep_blank_values=True)
                if params or parsed.query:
                    self._error(400, "invalid_query", "The research improvement endpoint does not accept query parameters.")
                    return
                reports = []
                try:
                    if not reports_dir.is_symlink() and reports_dir.is_dir():
                        ids = sorted((path.stem for path in reports_dir.glob("evaluation_*.json") if EVALUATION_ID_PATTERN.fullmatch(path.stem)), reverse=True)[:100]
                        for report_id in ids:
                            report = self._evaluation_summary(report_id)
                            if report is not None:
                                reports.append(report)
                    result = analyze_adaptive_improvement(reports)
                except (OSError, ValueError):
                    self._error(500, "analysis_unavailable", "Local evaluation history could not be analysed.")
                    return
                self._send(200, result)
                return
            if parsed.path == "/api/research/insights":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if params or parsed.query:
                        raise ValueError("The research insights endpoint does not accept query parameters.")
                    goals = research.list_goals(limit=100)
                    experiments = research.list_experiments(limit=100)
                    evidence = []
                    for experiment in experiments:
                        links = research.list_evidence(int(experiment["id"]))
                        experiment["has_evidence"] = bool(links)
                        for link in links:
                            report = self._evaluation_summary(str(link["report_id"]))
                            if report is None:
                                evidence.append({"available": False, "link": link})
                                continue
                            selected_ids = set(link["case_ids"])
                            selected = [case for case in report["cases"] if case["case_id"] in selected_ids]
                            evidence.append({"available": True, "link": link, "summary": {
                                "selected_case_count": len(selected),
                                "quality_flags": sorted({flag for case in selected for flag in case["quality_flags"]}),
                            }})
                    result = analyze_research_history(goals, experiments, evidence)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, result)
                return
            if parsed.path == "/api/research/goals":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if set(params) - {"limit", "offset"} or any(len(v) != 1 for v in params.values()):
                        raise ValueError("Only limit and offset query parameters are supported.")
                    limit = int(params.get("limit", ["50"])[0])
                    offset = int(params.get("offset", ["0"])[0])
                    items = research.list_goals(limit, offset)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, {"items": items, "count": len(items), "limit": limit, "offset": offset})
                return
            evidence_match = re.fullmatch(r"/api/research/experiments/([0-9]+)/evidence", parsed.path)
            if evidence_match:
                experiment_id = int(evidence_match.group(1))
                try:
                    links = research.list_evidence(experiment_id)
                except ResearchError as exc:
                    self._error(404, "experiment_not_found", str(exc))
                    return
                evidence_items = []
                for link in links:
                    report = self._evaluation_summary(str(link["report_id"]))
                    if report is None:
                        evidence_items.append({"link": link, "available": False, "summary": None})
                        continue
                    selected_ids = set(link["case_ids"])
                    selected = [case for case in report["cases"] if case["case_id"] in selected_ids]
                    valid = sum(case["status"] == "valid_plan" for case in selected)
                    failed = sum(case["status"] == "failed" for case in selected)
                    checks_present = sum(case["requirement_check"] == "all_phrases_present" for case in selected)
                    checks_missing = sum(case["requirement_check"] == "needs_human_review" for case in selected)
                    scored = sum(case["human_scored"] for case in selected)
                    durations = [case["duration_ms"] for case in selected if isinstance(case["duration_ms"], (int, float))]
                    flags = sorted({flag for case in selected for flag in case["quality_flags"]})
                    evidence_items.append({
                        "link": link, "available": True,
                        "summary": {"report_id": report["id"], "created_at": report["created_at"],
                                    "model": report["model"], "selected_case_count": len(selected),
                                    "missing_case_ids": sorted(selected_ids - {case["case_id"] for case in selected}),
                                    "valid_plans": valid, "failed_cases": failed,
                                    "exact_phrase_all_present": checks_present,
                                    "exact_phrase_needs_review": checks_missing,
                                    "report_embedded_human_scored_cases": scored,
                                    "mean_wall_duration_ms": round(sum(durations) / len(durations), 2) if durations else None,
                                    "quality_flags": flags}
                    })
                self._send(200, {"experiment_id": experiment_id, "items": evidence_items,
                                 "count": len(evidence_items), "method": "redacted_report_case_aggregation_v1",
                                 "limitations": ["Structural/runtime counts are not semantic quality or intelligence measures.",
                                                 "Exact-phrase presence is not semantic validation.",
                                                 "Browser-local human reviews are not included; only scores embedded in the report are counted.",
                                                 "Summaries are computed from the current local report when read."]})
                return
            if parsed.path == "/api/research/experiments":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if set(params) - {"goal_id", "limit", "offset"} or any(len(v) != 1 for v in params.values()):
                        raise ValueError("Only goal_id, limit, and offset query parameters are supported.")
                    goal_id = int(params["goal_id"][0]) if "goal_id" in params else None
                    if goal_id is not None and research.get_goal(goal_id) is None:
                        self._error(404, "goal_not_found", "Research goal not found.")
                        return
                    limit = int(params.get("limit", ["50"])[0])
                    offset = int(params.get("offset", ["0"])[0])
                    items = research.list_experiments(goal_id, limit, offset)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, {"items": items, "count": len(items), "limit": limit, "offset": offset})
                return
            if parsed.path == "/api/evaluations":
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if set(params) - {"limit", "offset"}:
                        raise ValueError("Only limit and offset query parameters are supported.")
                    if any(len(values) != 1 for values in params.values()):
                        raise ValueError("Duplicate query parameters are not allowed.")
                    limit = int(params.get("limit", ["20"])[0])
                    offset = int(params.get("offset", ["0"])[0])
                    if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
                        raise ValueError("limit must be 1..100 and offset must be 0..10000.")
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                summaries = []
                try:
                    if reports_dir.is_dir() and not reports_dir.is_symlink():
                        ids = sorted(
                            (path.stem for path in reports_dir.iterdir()
                             if path.name.endswith(".json") and EVALUATION_ID_PATTERN.fullmatch(path.stem)
                             and not path.is_symlink()),
                            reverse=True,
                        )
                        for report_id in ids:
                            item = self._evaluation_summary(report_id)
                            if item is not None:
                                summaries.append(item)
                except OSError:
                    summaries = []
                page = summaries[offset:offset + limit]
                self._send(200, {"items": page, "count": len(page), "total": len(summaries), "limit": limit, "offset": offset, "redacted": True})
                return
            evaluation_match = re.fullmatch(r"/api/evaluations/([^/]+)", parsed.path)
            if evaluation_match:
                report_id = evaluation_match.group(1)
                item = self._evaluation_summary(report_id)
                if item is None:
                    self._error(404, "evaluation_not_found", "Evaluation report not found.")
                else:
                    self._send(200, item)
                return
            history_match = re.fullmatch(r"/api/memories/([0-9]+)/history", parsed.path)
            if history_match:
                memory_id = int(history_match.group(1))
                params = parse_qs(parsed.query, keep_blank_values=True)
                try:
                    if set(params) - {"limit"} or any(len(values) != 1 for values in params.values()):
                        raise ValueError("Only one limit query parameter is supported.")
                    limit = int(params.get("limit", ["50"])[0])
                    if not 1 <= limit <= 100:
                        raise ValueError("limit must be between 1 and 100.")
                    if store.get(memory_id) is None:
                        self._error(404, "memory_not_found", "Memory not found.")
                        return
                    revisions = store.history(memory_id, limit)
                except ValueError as exc:
                    self._error(400, "invalid_query", str(exc))
                    return
                self._send(200, {"memory_id": memory_id, "items": revisions, "count": len(revisions)})
                return
            match = re.fullmatch(r"/api/memories/([0-9]+)", parsed.path)
            if match:
                memory_id = int(match.group(1))
                try:
                    entry = store.get(memory_id)
                except ValueError as exc:
                    self._error(400, "invalid_memory_id", str(exc))
                    return
                if entry is None:
                    self._error(404, "memory_not_found", "Memory not found.")
                else:
                    self._send(200, entry.to_dict())
                return
            self._error(404, "not_found", "Route not found.")

        def do_POST(self) -> None:  # noqa: N802 - stdlib handler contract
            match = re.fullmatch(r"/api/memories/([0-9]+)/restore", urlsplit(self.path).path)
            if match:
                try:
                    payload = self._read_body()
                    if set(payload) != {"revision_id", "expected_updated_at"}:
                        raise APIRequestError("revision_id and expected_updated_at are required.")
                    revision_id = payload["revision_id"]
                    expected = payload["expected_updated_at"]
                    if isinstance(revision_id, bool) or not isinstance(revision_id, int) or revision_id < 1:
                        raise APIRequestError("revision_id must be a positive integer.")
                    if not isinstance(expected, str) or not expected or len(expected) > 64:
                        raise APIRequestError("expected_updated_at must be a timestamp string.")
                    entry = store.restore(int(match.group(1)), revision_id, expected_updated_at=expected)
                except APIRequestError as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                except MemoryErrorBase as exc:
                    self._error(409, "memory_conflict", str(exc))
                    return
                except ValueError as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(200, entry.to_dict())
                return

            path = urlsplit(self.path).path
            decision_register = re.fullmatch(r"/api/research/cycle-decisions/([0-9]+)/register", path)
            if decision_register:
                try:
                    payload = self._read_body()
                    if payload:
                        raise APIRequestError("Registration accepts an empty JSON object only.")
                    experiment = research.register_approved_cycle(int(decision_register.group(1)))
                except ResearchConflict as exc:
                    self._error(409, "research_conflict", str(exc))
                    return
                except ResearchError as exc:
                    self._error(404, "decision_not_found", str(exc))
                    return
                except (APIRequestError, ValueError, TypeError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(201, {"experiment": experiment, "executed": False})
                return
            if path == "/api/research/cycle-decisions":
                try:
                    payload = self._read_body()
                    required = {"proposal_id", "goal_id", "title", "hypothesis", "method", "decision"}
                    allowed = required | {"rationale"}
                    if set(payload) - allowed or not required.issubset(payload):
                        raise APIRequestError("Required fields: proposal_id, goal_id, title, hypothesis, method, decision; optional: rationale.")
                    goal_id = payload["goal_id"]
                    if isinstance(goal_id, bool) or not isinstance(goal_id, int) or goal_id < 1:
                        raise APIRequestError("goal_id must be a positive integer.")
                    item = research.create_cycle_decision(payload["proposal_id"], goal_id,
                        payload["title"], payload["hypothesis"], payload["method"],
                        payload["decision"], payload.get("rationale", ""))
                except ResearchConflict as exc:
                    self._error(409, "research_conflict", str(exc))
                    return
                except ResearchError as exc:
                    self._error(404, "goal_not_found", str(exc))
                    return
                except (APIRequestError, ValueError, TypeError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(201, item)
                return
            if path == "/api/research/suggestions":
                try:
                    payload = self._read_body()
                    if set(payload) != {"goal_id", "memory_ids"}:
                        raise APIRequestError("goal_id and memory_ids are required; no other fields are supported.")
                    goal_id = payload["goal_id"]
                    memory_ids = payload["memory_ids"]
                    if isinstance(goal_id, bool) or not isinstance(goal_id, int) or goal_id < 1:
                        raise APIRequestError("goal_id must be a positive integer.")
                    if not isinstance(memory_ids, list) or not 1 <= len(memory_ids) <= 10 or any(
                        isinstance(item, bool) or not isinstance(item, int) or item < 1 for item in memory_ids
                    ):
                        raise APIRequestError("memory_ids must contain between 1 and 10 positive integer IDs.")
                    if len(memory_ids) != len(set(memory_ids)):
                        raise APIRequestError("memory_ids must not contain duplicates.")
                    goal = research.get_goal(goal_id)
                    if goal is None:
                        self._error(404, "goal_not_found", "Research goal not found.")
                        return
                    selected_memories = []
                    for memory_id in memory_ids:
                        entry = store.get(memory_id)
                        if entry is None:
                            raise APIRequestError(f"Selected memory ID {memory_id} does not exist.")
                        selected_memories.append(entry.to_dict())
                    existing = research.list_experiments(goal_id=goal_id, limit=100)
                    result = suggest_experiments(goal, selected_memories, existing)
                except APIRequestError as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                except (TypeError, ValueError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(200, result)
                return
            if path == "/api/research/goals":
                try:
                    payload = self._read_body()
                    if set(payload) - {"title", "description"}:
                        raise APIRequestError("Only title and description are supported.")
                    item = research.create_goal(payload.get("title"), payload.get("description", ""))
                except (APIRequestError, ValueError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(201, item)
                return
            evidence_match = re.fullmatch(r"/api/research/experiments/([0-9]+)/evidence", path)
            if evidence_match:
                try:
                    payload = self._read_body()
                    if set(payload) - {"report_id", "case_ids", "note"} or not {"report_id", "case_ids"}.issubset(payload):
                        raise APIRequestError("report_id and case_ids are required; optional field: note.")
                    report_id = payload["report_id"]
                    report = self._evaluation_summary(report_id) if isinstance(report_id, str) else None
                    if report is None:
                        self._error(404, "evaluation_not_found", "A valid local evaluation report is required.")
                        return
                    case_ids = payload["case_ids"]
                    if not isinstance(case_ids, list):
                        raise APIRequestError("case_ids must be an array.")
                    known = {case["case_id"] for case in report["cases"]}
                    unknown = sorted(set(case_ids) - known) if all(isinstance(item, str) for item in case_ids) else []
                    if unknown:
                        raise APIRequestError("Unknown case IDs: " + ", ".join(unknown))
                    item = research.link_evaluation_evidence(int(evidence_match.group(1)), report_id,
                                                             case_ids, payload.get("note", ""))
                except ResearchConflict as exc:
                    self._error(409, "research_conflict", str(exc))
                    return
                except ResearchError as exc:
                    self._error(404, "experiment_not_found", str(exc))
                    return
                except (APIRequestError, ValueError, TypeError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(201, item)
                return
            if path == "/api/research/experiments":
                try:
                    payload = self._read_body()
                    if set(payload) - {"goal_id", "title", "hypothesis", "method", "notes"}:
                        raise APIRequestError("Unknown experiment fields are not allowed.")
                    item = research.create_experiment(
                        payload.get("goal_id"), payload.get("title"), payload.get("hypothesis"),
                        payload.get("method", ""), payload.get("notes", ""),
                    )
                except ResearchError as exc:
                    self._error(404, "goal_not_found", str(exc))
                    return
                except (APIRequestError, ValueError, TypeError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(201, item)
                return
            if urlsplit(self.path).path != "/api/plans":
                self._error(404, "not_found", "Route not found.")
                return
            try:
                payload = self._read_body()
                allowed = {"goal", "model", "max_tokens", "timeout", "memory_ids", "requirements"}
                unknown = set(payload) - allowed
                if unknown:
                    raise APIRequestError("Unknown fields: " + ", ".join(sorted(unknown)))
                goal = payload.get("goal")
                if not isinstance(goal, str) or not goal.strip() or len(goal) > 4000:
                    raise APIRequestError("goal must be a non-empty string of at most 4000 characters.")
                model = payload.get("model", DEFAULT_MODEL)
                if not isinstance(model, str) or not model.strip() or len(model) > 128:
                    raise APIRequestError("model must be a non-empty string of at most 128 characters.")
                max_tokens = payload.get("max_tokens", 96)
                if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or not 1 <= max_tokens <= 256:
                    raise APIRequestError("max_tokens must be an integer between 1 and 256.")
                timeout = payload.get("timeout", 45)
                if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or (isinstance(timeout, float) and not math.isfinite(timeout)) or not 1 <= timeout <= 120:
                    raise APIRequestError("timeout must be a finite number between 1 and 120 seconds.")
                memory_ids = payload.get("memory_ids", [])
                if not isinstance(memory_ids, list) or len(memory_ids) > 10 or any(
                    isinstance(item, bool) or not isinstance(item, int) or item < 1 for item in memory_ids
                ):
                    raise APIRequestError("memory_ids must contain at most 10 positive integer IDs.")
                if len(memory_ids) != len(set(memory_ids)):
                    raise APIRequestError("memory_ids must not contain duplicates.")
                for memory_id in memory_ids:
                    if store.get(memory_id) is None:
                        raise APIRequestError(f"Selected memory ID {memory_id} does not exist.")
                requirements = payload.get("requirements", [])
                if not isinstance(requirements, list) or len(requirements) > 10 or any(
                    not isinstance(item, str) or not item.strip() or len(item.strip()) > 120
                    for item in requirements
                ):
                    raise APIRequestError("requirements must contain at most 10 non-empty strings of at most 120 characters.")
                if len(requirements) != len(set(requirements)):
                    raise APIRequestError("requirements must not contain duplicates.")
            except APIRequestError as exc:
                self._error(400, "invalid_request", str(exc))
                return
            except (TypeError, ValueError) as exc:
                self._error(400, "invalid_request", str(exc))
                return

            try:
                plan = create_planner(float(timeout)).create_plan(
                    goal, model=model, max_tokens=max_tokens,
                    memory_ids=memory_ids, requirements=requirements,
                )
            except (PlanningError, OllamaError, ValueError) as exc:
                self._error(502, "planner_unavailable_or_invalid_output", str(exc), execution_performed=False)
                return
            self._send(200, plan.to_dict())

        def do_PUT(self) -> None:  # noqa: N802 - stdlib handler contract
            path = urlsplit(self.path).path
            goal_match = re.fullmatch(r"/api/research/goals/([0-9]+)/status", path)
            if goal_match:
                try:
                    payload = self._read_body()
                    if set(payload) != {"status", "expected_updated_at"}:
                        raise APIRequestError("status and expected_updated_at are required.")
                    item = research.update_goal_status(int(goal_match.group(1)), payload["status"], payload["expected_updated_at"])
                except ResearchConflict as exc:
                    self._error(409, "research_conflict", str(exc))
                    return
                except ResearchError as exc:
                    self._error(404, "goal_not_found", str(exc))
                    return
                except (APIRequestError, ValueError, TypeError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(200, item)
                return
            experiment_match = re.fullmatch(r"/api/research/experiments/([0-9]+)/status", path)
            if experiment_match:
                try:
                    payload = self._read_body()
                    if set(payload) != {"status", "outcome", "notes", "expected_updated_at"}:
                        raise APIRequestError("status, outcome, notes, and expected_updated_at are required.")
                    item = research.update_experiment_status(
                        int(experiment_match.group(1)), payload["status"], payload["outcome"],
                        payload["notes"], payload["expected_updated_at"],
                    )
                except ResearchConflict as exc:
                    self._error(409, "research_conflict", str(exc))
                    return
                except ResearchError as exc:
                    self._error(404, "experiment_not_found", str(exc))
                    return
                except (APIRequestError, ValueError, TypeError, KeyError) as exc:
                    self._error(400, "invalid_request", str(exc))
                    return
                self._send(200, item)
                return
            match = re.fullmatch(r"/api/memories/([0-9]+)", path)
            if not match:
                self._method_not_allowed()
                return
            try:
                payload = self._read_body()
                if set(payload) - {"content", "tags", "expected_updated_at"}:
                    raise APIRequestError("Only content, tags, and expected_updated_at fields are supported.")
                content = payload.get("content")
                if not isinstance(content, str) or not content.strip() or len(content) > 12000:
                    raise APIRequestError("content must be a non-empty string of at most 12000 characters.")
                current = store.get(int(match.group(1)))
                if current is None:
                    self._error(404, "memory_not_found", "Memory not found.")
                    return
                tags = payload.get("tags", list(current.tags))
                if not isinstance(tags, list) or len(tags) > 20 or any(not isinstance(tag, str) for tag in tags):
                    raise APIRequestError("tags must be a list of at most 20 strings.")
                expected = payload.get("expected_updated_at")
                if not isinstance(expected, str) or not expected or len(expected) > 64:
                    raise APIRequestError("expected_updated_at is required and must be a timestamp string.")
                entry = store.update(int(match.group(1)), content, tags, expected_updated_at=expected)
            except APIRequestError as exc:
                self._error(400, "invalid_request", str(exc))
                return
            except ValueError as exc:
                self._error(400, "invalid_request", str(exc))
                return
            except MemoryErrorBase as exc:
                self._error(409, "memory_conflict", str(exc))
                return
            self._send(200, entry.to_dict())

        def _method_not_allowed(self) -> None:
            body = json.dumps({"error": {"code": "method_not_allowed", "message": "This HTTP method is not supported."}}).encode("utf-8")
            self.send_response(405)
            self.send_header("Allow", "GET, POST, PUT")
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_PATCH(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def do_DELETE(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def do_HEAD(self) -> None:  # noqa: N802
            self._method_not_allowed()

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8766) -> None:
    """Serve the API on loopback only; public bind addresses are rejected."""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("The API may bind only to a loopback address.")
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("port must be between 1024 and 65535.")
    server = ThreadingHTTPServer((host, port), make_handler())
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
