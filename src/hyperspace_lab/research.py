"""Persistent, explicitly maintained research goals and experiment records.

Records are metadata and notes only. Creating an experiment never executes it,
invokes a model, selects memories, or performs external actions.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .memory import default_database_path

GOAL_STATUSES = {"active", "paused", "completed", "archived"}
EXPERIMENT_STATUSES = {"planned", "running", "completed", "cancelled"}
MAX_TITLE = 160
MAX_DESCRIPTION = 4000
MAX_NOTES = 8000


class ResearchError(RuntimeError):
    """Base error for research tracking."""


class ResearchConflict(ResearchError):
    """Raised when a record changed since it was read."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class ResearchStore:
    """SQLite research tracker sharing the private application database."""

    def __init__(self, db_path: str | os.PathLike[str] | None = None) -> None:
        self.db_path = Path(db_path).expanduser() if db_path else default_database_path()
        if self.db_path.is_symlink():
            raise ValueError("Refusing to use a symbolic link as the research database.")
        self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._initialise()
        try:
            if self.db_path.exists():
                os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialise(self) -> None:
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS research_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_research_goals_status ON research_goals(status, id DESC)")
            db.execute("""CREATE TABLE IF NOT EXISTS research_experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                hypothesis TEXT NOT NULL,
                method TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'planned',
                outcome TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(goal_id) REFERENCES research_goals(id) ON DELETE RESTRICT
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_research_experiments_goal ON research_experiments(goal_id, id DESC)")
            db.execute("""CREATE TABLE IF NOT EXISTS research_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER NOT NULL,
                report_id TEXT NOT NULL,
                case_ids_json TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE(experiment_id, report_id),
                FOREIGN KEY(experiment_id) REFERENCES research_experiments(id) ON DELETE RESTRICT
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_research_evidence_experiment ON research_evidence(experiment_id, id DESC)")
            db.execute("""CREATE TABLE IF NOT EXISTS research_cycle_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proposal_id TEXT NOT NULL UNIQUE,
                goal_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                hypothesis TEXT NOT NULL,
                method TEXT NOT NULL DEFAULT '',
                decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
                rationale TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                registered_experiment_id INTEGER UNIQUE,
                FOREIGN KEY(goal_id) REFERENCES research_goals(id) ON DELETE RESTRICT,
                FOREIGN KEY(registered_experiment_id) REFERENCES research_experiments(id) ON DELETE RESTRICT
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_research_cycle_decisions_goal ON research_cycle_decisions(goal_id, id DESC)")

    @staticmethod
    def _clean_text(value: str, field: str, maximum: int, *, required: bool = False) -> str:
        if not isinstance(value, str):
            raise ValueError(f"{field} must be a string.")
        clean = value.strip()
        if required and not clean:
            raise ValueError(f"{field} must not be empty.")
        if len(clean) > maximum:
            raise ValueError(f"{field} must be at most {maximum} characters.")
        return clean

    @staticmethod
    def _positive_id(value: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("ID must be a positive integer.")
        return value

    def create_goal(self, title: str, description: str = "") -> dict[str, object]:
        title = self._clean_text(title, "title", MAX_TITLE, required=True)
        description = self._clean_text(description, "description", MAX_DESCRIPTION)
        now = _now()
        with self._connection() as db:
            cursor = db.execute(
                "INSERT INTO research_goals(title, description, status, created_at, updated_at) VALUES (?, ?, 'active', ?, ?)",
                (title, description, now, now),
            )
            row = db.execute("SELECT * FROM research_goals WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)

    def list_goals(self, limit: int = 50, offset: int = 0) -> list[dict[str, object]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100.")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 10000:
            raise ValueError("offset must be between 0 and 10000.")
        with self._connection() as db:
            rows = db.execute("SELECT * FROM research_goals ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return [dict(row) for row in rows]

    def get_goal(self, goal_id: int) -> dict[str, object] | None:
        goal_id = self._positive_id(goal_id)
        with self._connection() as db:
            row = db.execute("SELECT * FROM research_goals WHERE id = ?", (goal_id,)).fetchone()
        return dict(row) if row else None

    def update_goal_status(self, goal_id: int, status: str, expected_updated_at: str) -> dict[str, object]:
        goal_id = self._positive_id(goal_id)
        if status not in GOAL_STATUSES:
            raise ValueError("status must be one of: " + ", ".join(sorted(GOAL_STATUSES)))
        if not isinstance(expected_updated_at, str) or not expected_updated_at or len(expected_updated_at) > 64:
            raise ValueError("expected_updated_at must be a timestamp string.")
        now = _now()
        with self._connection() as db:
            row = db.execute("SELECT * FROM research_goals WHERE id = ?", (goal_id,)).fetchone()
            if row is None:
                raise ResearchError("Research goal not found.")
            if row["updated_at"] != expected_updated_at:
                raise ResearchConflict("Research goal changed since it was opened.")
            if row["status"] != status:
                db.execute("UPDATE research_goals SET status = ?, updated_at = ? WHERE id = ?", (status, now, goal_id))
            updated = db.execute("SELECT * FROM research_goals WHERE id = ?", (goal_id,)).fetchone()
        return dict(updated)

    def create_experiment(self, goal_id: int, title: str, hypothesis: str,
                          method: str = "", notes: str = "") -> dict[str, object]:
        goal_id = self._positive_id(goal_id)
        title = self._clean_text(title, "title", MAX_TITLE, required=True)
        hypothesis = self._clean_text(hypothesis, "hypothesis", MAX_DESCRIPTION, required=True)
        method = self._clean_text(method, "method", MAX_DESCRIPTION)
        notes = self._clean_text(notes, "notes", MAX_NOTES)
        now = _now()
        with self._connection() as db:
            if db.execute("SELECT 1 FROM research_goals WHERE id = ?", (goal_id,)).fetchone() is None:
                raise ResearchError("Research goal not found.")
            cursor = db.execute(
                """INSERT INTO research_experiments
                (goal_id, title, hypothesis, method, status, outcome, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'planned', '', ?, ?, ?)""",
                (goal_id, title, hypothesis, method, notes, now, now),
            )
            row = db.execute("SELECT * FROM research_experiments WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)

    def list_experiments(self, goal_id: int | None = None, limit: int = 50, offset: int = 0) -> list[dict[str, object]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100.")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 10000:
            raise ValueError("offset must be between 0 and 10000.")
        with self._connection() as db:
            if goal_id is None:
                rows = db.execute("SELECT * FROM research_experiments ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            else:
                goal_id = self._positive_id(goal_id)
                rows = db.execute("SELECT * FROM research_experiments WHERE goal_id = ? ORDER BY id DESC LIMIT ? OFFSET ?", (goal_id, limit, offset)).fetchall()
        return [dict(row) for row in rows]

    def update_experiment_status(self, experiment_id: int, status: str, outcome: str,
                                 notes: str, expected_updated_at: str) -> dict[str, object]:
        experiment_id = self._positive_id(experiment_id)
        if status not in EXPERIMENT_STATUSES:
            raise ValueError("status must be one of: " + ", ".join(sorted(EXPERIMENT_STATUSES)))
        outcome = self._clean_text(outcome, "outcome", MAX_DESCRIPTION)
        notes = self._clean_text(notes, "notes", MAX_NOTES)
        if not isinstance(expected_updated_at, str) or not expected_updated_at or len(expected_updated_at) > 64:
            raise ValueError("expected_updated_at must be a timestamp string.")
        now = _now()
        with self._connection() as db:
            row = db.execute("SELECT * FROM research_experiments WHERE id = ?", (experiment_id,)).fetchone()
            if row is None:
                raise ResearchError("Experiment not found.")
            if row["updated_at"] != expected_updated_at:
                raise ResearchConflict("Experiment changed since it was opened.")
            db.execute("UPDATE research_experiments SET status = ?, outcome = ?, notes = ?, updated_at = ? WHERE id = ?",
                       (status, outcome, notes, now, experiment_id))
            updated = db.execute("SELECT * FROM research_experiments WHERE id = ?", (experiment_id,)).fetchone()
        return dict(updated)

    def create_cycle_decision(self, proposal_id: str, goal_id: int, title: str,
                              hypothesis: str, method: str, decision: str,
                              rationale: str = "") -> dict[str, object]:
        if not isinstance(proposal_id, str) or not proposal_id.strip() or len(proposal_id) > 200:
            raise ValueError("proposal_id must be a non-empty string up to 200 characters.")
        goal_id = self._positive_id(goal_id)
        title = self._clean_text(title, "title", MAX_TITLE, required=True)
        hypothesis = self._clean_text(hypothesis, "hypothesis", MAX_DESCRIPTION, required=True)
        method = self._clean_text(method, "method", MAX_DESCRIPTION)
        if decision not in {"approved", "rejected"}:
            raise ValueError("decision must be approved or rejected.")
        rationale = self._clean_text(rationale, "rationale", 1000)
        now = _now()
        with self._connection() as db:
            if db.execute("SELECT 1 FROM research_goals WHERE id = ?", (goal_id,)).fetchone() is None:
                raise ResearchError("Research goal not found.")
            try:
                cursor = db.execute("""INSERT INTO research_cycle_decisions
                    (proposal_id, goal_id, title, hypothesis, method, decision, rationale, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (proposal_id.strip(), goal_id, title, hypothesis, method, decision, rationale, now))
            except sqlite3.IntegrityError as exc:
                raise ResearchConflict("A decision already exists for this proposal. Decisions are immutable.") from exc
            row = db.execute("SELECT * FROM research_cycle_decisions WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)

    def list_cycle_decisions(self, limit: int = 100) -> list[dict[str, object]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100.")
        with self._connection() as db:
            rows = db.execute("SELECT * FROM research_cycle_decisions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def register_approved_cycle(self, decision_id: int) -> dict[str, object]:
        decision_id = self._positive_id(decision_id)
        now = _now()
        with self._connection() as db:
            decision = db.execute("SELECT * FROM research_cycle_decisions WHERE id = ?", (decision_id,)).fetchone()
            if decision is None:
                raise ResearchError("Research cycle decision not found.")
            if decision["decision"] != "approved":
                raise ResearchConflict("Only an explicitly approved proposal can be registered.")
            if decision["registered_experiment_id"] is not None:
                raise ResearchConflict("This approved proposal has already been registered.")
            cursor = db.execute("""INSERT INTO research_experiments
                (goal_id, title, hypothesis, method, status, outcome, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'planned', '', ?, ?, ?)""",
                (decision["goal_id"], decision["title"], decision["hypothesis"], decision["method"],
                 f"Registered from approved research cycle decision #{decision_id}.", now, now))
            experiment = db.execute("SELECT * FROM research_experiments WHERE id = ?", (cursor.lastrowid,)).fetchone()
            db.execute("UPDATE research_cycle_decisions SET registered_experiment_id = ? WHERE id = ?",
                       (cursor.lastrowid, decision_id))
        return dict(experiment)

    def link_evaluation_evidence(self, experiment_id: int, report_id: str,
                                 case_ids: list[str], note: str = "") -> dict[str, object]:
        experiment_id = self._positive_id(experiment_id)
        if not isinstance(report_id, str) or not report_id or len(report_id) > 80:
            raise ValueError("report_id must be a non-empty string up to 80 characters.")
        if not isinstance(case_ids, list) or not 1 <= len(case_ids) <= 100:
            raise ValueError("case_ids must contain between 1 and 100 case IDs.")
        if any(not isinstance(item, str) or not item or len(item) > 80 for item in case_ids):
            raise ValueError("Every case ID must be a non-empty string up to 80 characters.")
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("Duplicate case IDs are not allowed.")
        note = self._clean_text(note, "note", 1000)
        now = _now()
        with self._connection() as db:
            if db.execute("SELECT 1 FROM research_experiments WHERE id = ?", (experiment_id,)).fetchone() is None:
                raise ResearchError("Experiment not found.")
            try:
                cursor = db.execute(
                    "INSERT INTO research_evidence(experiment_id, report_id, case_ids_json, note, created_at) VALUES (?, ?, ?, ?, ?)",
                    (experiment_id, report_id, json_dumps(case_ids), note, now),
                )
            except sqlite3.IntegrityError as exc:
                raise ResearchConflict("This evaluation report is already linked to this experiment.") from exc
            row = db.execute("SELECT * FROM research_evidence WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._evidence_dict(row)

    @staticmethod
    def _evidence_dict(row: sqlite3.Row) -> dict[str, object]:
        return {"id": row["id"], "experiment_id": row["experiment_id"],
                "report_id": row["report_id"], "case_ids": json_loads(row["case_ids_json"]),
                "note": row["note"], "created_at": row["created_at"]}

    def list_evidence(self, experiment_id: int) -> list[dict[str, object]]:
        experiment_id = self._positive_id(experiment_id)
        with self._connection() as db:
            if db.execute("SELECT 1 FROM research_experiments WHERE id = ?", (experiment_id,)).fetchone() is None:
                raise ResearchError("Experiment not found.")
            rows = db.execute("SELECT * FROM research_evidence WHERE experiment_id = ? ORDER BY id DESC", (experiment_id,)).fetchall()
        return [self._evidence_dict(row) for row in rows]


def json_dumps(value: object) -> str:
    import json
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def json_loads(value: str) -> object:
    import json
    return json.loads(value)
