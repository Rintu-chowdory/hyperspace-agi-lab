"""Explicit, local SQLite memory storage.

Memory is treated as data only. This module does not feed stored content into
prompts, execute it, or access files outside the selected database path.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Sequence

MAX_CONTENT_CHARS = 12_000
MAX_TAGS = 20
MAX_TAG_CHARS = 48
DEFAULT_LIST_LIMIT = 50
MAX_LIST_LIMIT = 500


class MemoryErrorBase(RuntimeError):
    """Base exception for memory storage errors."""


@dataclass(frozen=True)
class MemoryEntry:
    id: int
    content: str
    tags: tuple[str, ...]
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["tags"] = list(self.tags)
        return result


def default_database_path() -> Path:
    """Return the private per-user application data path."""
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return data_home / "hyperspace-agi-lab" / "memory.sqlite3"


class MemoryStore:
    """SQLite-backed store with explicit, bounded operations."""

    def __init__(self, db_path: str | os.PathLike[str] | None = None) -> None:
        self.db_path = Path(db_path).expanduser() if db_path else default_database_path()
        if self.db_path.is_symlink():
            raise ValueError("Refusing to use a symbolic link as the memory database.")
        self.db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if db_path is None:
            try:
                os.chmod(self.db_path.parent, 0o700)
            except OSError:
                pass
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
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_created_at "
                "ON memories(created_at DESC, id DESC)"
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS memory_revisions (
                    revision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    memory_id INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_memory_revisions_memory "
                "ON memory_revisions(memory_id, revision_id DESC)"
            )

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="microseconds")

    @staticmethod
    def _validate_tags(tags: Sequence[str] | None) -> tuple[str, ...]:
        if tags is None:
            return ()
        if isinstance(tags, (str, bytes)):
            raise ValueError("tags must be a sequence of tag strings, not one string.")
        values: list[str] = []
        for tag in tags:
            if not isinstance(tag, str):
                raise ValueError("Every tag must be a string.")
            clean = tag.strip()
            if not clean:
                continue
            if len(clean) > MAX_TAG_CHARS:
                raise ValueError(f"Each tag must be at most {MAX_TAG_CHARS} characters.")
            if clean.casefold() not in {item.casefold() for item in values}:
                values.append(clean)
        if len(values) > MAX_TAGS:
            raise ValueError(f"A memory can have at most {MAX_TAGS} tags.")
        return tuple(values)

    @staticmethod
    def _entry(row: sqlite3.Row) -> MemoryEntry:
        try:
            parsed_tags = json.loads(row["tags_json"])
        except (TypeError, json.JSONDecodeError) as exc:
            raise MemoryErrorBase("Stored memory tags are invalid JSON.") from exc
        if not isinstance(parsed_tags, list) or not all(
            isinstance(tag, str) for tag in parsed_tags
        ):
            raise MemoryErrorBase("Stored memory tags have an invalid format.")
        return MemoryEntry(
            id=int(row["id"]),
            content=str(row["content"]),
            tags=tuple(parsed_tags),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def save(self, content: str, tags: Sequence[str] | None = None) -> MemoryEntry:
        """Save one explicitly supplied memory and return its entry."""
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Memory content must be a non-empty string.")
        clean_content = content.strip()
        if len(clean_content) > MAX_CONTENT_CHARS:
            raise ValueError(f"Memory content must be at most {MAX_CONTENT_CHARS} characters.")
        clean_tags = self._validate_tags(tags)
        now = self._now()
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT INTO memories(content, tags_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (clean_content, json.dumps(clean_tags, ensure_ascii=False), now, now),
            )
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        if row is None:
            raise MemoryErrorBase("Memory was saved but could not be read back.")
        return self._entry(row)

    def get(self, memory_id: int) -> MemoryEntry | None:
        """Return one memory by ID, or None when it does not exist."""
        self._validate_id(memory_id)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
        return self._entry(row) if row is not None else None

    def list_entries(
        self, limit: int = DEFAULT_LIST_LIMIT, offset: int = 0
    ) -> list[MemoryEntry]:
        """List newest memories first with a bounded page size."""
        self._validate_pagination(limit, offset)
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM memories ORDER BY created_at DESC, id DESC "
                "LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [self._entry(row) for row in rows]

    def search(self, query: str, limit: int = DEFAULT_LIST_LIMIT) -> list[MemoryEntry]:
        """Search content and tags using a literal, case-insensitive substring."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query must be a non-empty string.")
        self._validate_pagination(limit, 0)
        literal = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{literal}%"
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM memories
                WHERE content LIKE ? ESCAPE '\\' COLLATE NOCASE
                   OR tags_json LIKE ? ESCAPE '\\' COLLATE NOCASE
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (pattern, pattern, limit),
            ).fetchall()
        return [self._entry(row) for row in rows]

    def search_diagnostics(self, query: str, limit: int = DEFAULT_LIST_LIMIT) -> list[dict[str, object]]:
        """Return deterministic, explainable lexical matches without prompt injection.

        Scores are heuristic relevance points, not probabilities or semantic
        similarity. Content phrase matches are weighted above token coverage;
        tag-token matches contribute a smaller, separately visible component.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query must be a non-empty string.")
        if len(query) > 120:
            raise ValueError("Search query must be at most 120 characters.")
        self._validate_pagination(limit, 0)
        clean_query = query.strip().casefold()
        terms = list(dict.fromkeys(re.findall(r"\w+", clean_query, flags=re.UNICODE)))
        if not terms:
            raise ValueError("Search query must contain at least one letter or number.")
        with self._connection() as connection:
            rows = connection.execute("SELECT * FROM memories").fetchall()
        matches: list[dict[str, object]] = []
        for row in rows:
            entry = self._entry(row)
            content = entry.content.casefold()
            tags_text = " ".join(entry.tags).casefold()
            content_words = set(re.findall(r"\w+", content, flags=re.UNICODE))
            tag_words = set(re.findall(r"\w+", tags_text, flags=re.UNICODE))
            content_terms = [term for term in terms if term in content_words]
            tag_terms = [term for term in terms if term in tag_words]
            phrase_match = clean_query in content
            if not phrase_match and not content_terms and not tag_terms:
                continue
            content_coverage = len(content_terms) / len(terms)
            tag_coverage = len(tag_terms) / len(terms)
            phrase_points = 100 if phrase_match else 0
            content_points = round(50 * content_coverage)
            tag_points = round(30 * tag_coverage)
            fields = []
            if phrase_match or content_terms:
                fields.append("content")
            if tag_terms:
                fields.append("tags")
            matches.append({
                "memory": entry.to_dict(),
                "relevance_score": phrase_points + content_points + tag_points,
                "score_components": {
                    "exact_phrase_content": phrase_points,
                    "content_term_coverage": content_points,
                    "tag_term_coverage": tag_points,
                },
                "matched_fields": fields,
                "matched_terms": list(dict.fromkeys(content_terms + tag_terms)),
                "query_terms": terms,
                "content_coverage": round(content_coverage, 3),
                "tag_coverage": round(tag_coverage, 3),
            })
        matches.sort(key=lambda item: (
            -int(item["relevance_score"]),
            -int(item["memory"]["id"]),
        ))
        return matches[:limit]

    def update(
        self, memory_id: int, content: str, tags: Sequence[str] | None = None,
        *, expected_updated_at: str | None = None,
    ) -> MemoryEntry:
        """Update one memory while preserving its previous state as a revision.

        expected_updated_at provides optimistic concurrency protection when an
        editor submits a snapshot that may have become stale.
        """
        self._validate_id(memory_id)
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Memory content must be a non-empty string.")
        clean_content = content.strip()
        if len(clean_content) > MAX_CONTENT_CHARS:
            raise ValueError(f"Memory content must be at most {MAX_CONTENT_CHARS} characters.")
        clean_tags = self._validate_tags(tags)
        now = self._now()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            if row is None:
                raise ValueError(f"Memory #{memory_id} does not exist.")
            if expected_updated_at is not None and row["updated_at"] != expected_updated_at:
                raise MemoryErrorBase("Memory changed since it was opened; reload before saving.")
            if row["content"] == clean_content and tuple(json.loads(row["tags_json"])) == clean_tags:
                return self._entry(row)
            connection.execute(
                "INSERT INTO memory_revisions(memory_id, content, tags_json, updated_at) VALUES (?, ?, ?, ?)",
                (memory_id, row["content"], row["tags_json"], row["updated_at"]),
            )
            connection.execute(
                "UPDATE memories SET content = ?, tags_json = ?, updated_at = ? WHERE id = ?",
                (clean_content, json.dumps(clean_tags, ensure_ascii=False), now, memory_id),
            )
            updated = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
        if updated is None:
            raise MemoryErrorBase("Updated memory could not be read back.")
        return self._entry(updated)

    def restore(
        self, memory_id: int, revision_id: int, *, expected_updated_at: str,
    ) -> MemoryEntry:
        """Restore a prior snapshot while preserving the current state as a revision."""
        self._validate_id(memory_id)
        if isinstance(revision_id, bool) or not isinstance(revision_id, int) or revision_id < 1:
            raise ValueError("Revision ID must be a positive integer.")
        if not isinstance(expected_updated_at, str) or not expected_updated_at:
            raise ValueError("expected_updated_at is required.")
        now = self._now()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
            if current is None:
                raise ValueError(f"Memory #{memory_id} does not exist.")
            if current["updated_at"] != expected_updated_at:
                raise MemoryErrorBase("Memory changed since it was opened; reload before restoring.")
            revision = connection.execute(
                "SELECT content, tags_json FROM memory_revisions WHERE revision_id = ? AND memory_id = ?",
                (revision_id, memory_id),
            ).fetchone()
            if revision is None:
                raise ValueError(f"Revision #{revision_id} does not exist for memory #{memory_id}.")
            connection.execute(
                "INSERT INTO memory_revisions(memory_id, content, tags_json, updated_at) VALUES (?, ?, ?, ?)",
                (memory_id, current["content"], current["tags_json"], current["updated_at"]),
            )
            connection.execute(
                "UPDATE memories SET content = ?, tags_json = ?, updated_at = ? WHERE id = ?",
                (revision["content"], revision["tags_json"], now, memory_id),
            )
            updated = connection.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        if updated is None:
            raise MemoryErrorBase("Restored memory could not be read back.")
        return self._entry(updated)

    def history(self, memory_id: int, limit: int = 100) -> list[dict[str, object]]:
        """Return prior snapshots, newest revision first; current state is separate."""
        self._validate_id(memory_id)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("history limit must be between 1 and 100.")
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT revision_id, content, tags_json, updated_at FROM memory_revisions "
                "WHERE memory_id = ? ORDER BY revision_id DESC LIMIT ?",
                (memory_id, limit),
            ).fetchall()
        result = []
        for row in rows:
            tags = json.loads(row["tags_json"])
            if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
                raise MemoryErrorBase("Stored memory revision tags have an invalid format.")
            result.append({
                "revision_id": int(row["revision_id"]), "memory_id": memory_id,
                "content": str(row["content"]), "tags": tags,
                "updated_at": str(row["updated_at"]),
            })
        return result

    def delete(self, memory_id: int) -> bool:
        """Delete exactly one memory by ID. Returns False if it was absent."""
        self._validate_id(memory_id)
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount == 1

    def export_json(self) -> str:
        """Return all entries as a versioned JSON export string."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM memories ORDER BY created_at ASC, id ASC"
            ).fetchall()
        payload = {
            "format": "hyperspace-agi-lab-memory",
            "format_version": 1,
            "exported_at": self._now(),
            "entries": [self._entry(row).to_dict() for row in rows],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    @staticmethod
    def _validate_id(memory_id: int) -> None:
        if isinstance(memory_id, bool) or not isinstance(memory_id, int) or memory_id < 1:
            raise ValueError("Memory ID must be a positive integer.")

    @staticmethod
    def _validate_pagination(limit: int, offset: int) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIST_LIMIT:
            raise ValueError(f"limit must be between 1 and {MAX_LIST_LIMIT}.")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer.")
