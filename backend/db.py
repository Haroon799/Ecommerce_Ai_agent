"""SQLite persistence layer for VeloraCart calls, transcripts, shopper leads, and memory."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.config import get_db_path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Database:
    """Thread-safe SQLite helper creating short-lived connections per operation."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS calls (
                    id TEXT PRIMARY KEY,
                    direction TEXT NOT NULL CHECK(direction IN ('inbound', 'outbound')),
                    customer_phone TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    active_language TEXT NOT NULL DEFAULT 'en',
                    languages_used_json TEXT NOT NULL DEFAULT '["en"]',
                    silence_retries INTEGER NOT NULL DEFAULT 0,
                    unclear_retries INTEGER NOT NULL DEFAULT 0,
                    interruption_count INTEGER NOT NULL DEFAULT 0,
                    duration_sec INTEGER NOT NULL DEFAULT 0,
                    qualification_status TEXT NOT NULL DEFAULT 'Pending',
                    qualification_score INTEGER NOT NULL DEFAULT 0,
                    next_action TEXT NOT NULL DEFAULT 'Continue shopping discovery',
                    failure_reason TEXT,
                    summary TEXT,
                    recording_permitted INTEGER NOT NULL DEFAULT 0,
                    audio_filename TEXT,
                    pending_clarification_json TEXT,
                    sentiment TEXT NOT NULL DEFAULT 'receptive',
                    created_at TEXT NOT NULL,
                    ended_at TEXT
                );

                CREATE TABLE IF NOT EXISTS turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    call_id TEXT NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
                    speaker TEXT NOT NULL CHECK(speaker IN ('agent', 'customer', 'system')),
                    language TEXT NOT NULL,
                    text TEXT NOT NULL,
                    intent TEXT,
                    event_type TEXT NOT NULL DEFAULT 'normal',
                    interrupted INTEGER NOT NULL DEFAULT 0,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS leads (
                    id TEXT PRIMARY KEY,
                    call_id TEXT UNIQUE NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
                    customer_phone TEXT NOT NULL,
                    customer_name TEXT,
                    requirement TEXT,
                    requirement_label TEXT,
                    budget_raw TEXT,
                    budget_inr INTEGER,
                    interest_level TEXT,
                    preferred_callback_time TEXT,
                    revisions_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_calls_phone ON calls(customer_phone);
                CREATE INDEX IF NOT EXISTS idx_turns_call ON turns(call_id);
                CREATE INDEX IF NOT EXISTS idx_leads_phone ON leads(customer_phone);
                """
            )

    def create_call(
        self,
        direction: str,
        customer_phone: str,
        active_language: str = "en",
        recording_permitted: bool = False,
        customer_name: str | None = None,
    ) -> dict[str, Any]:
        call_id = f"CALL-{uuid.uuid4().hex[:8].upper()}"
        lead_id = f"SHOP-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO calls (
                    id, direction, customer_phone, status, active_language,
                    languages_used_json, recording_permitted, created_at
                ) VALUES (?, ?, ?, 'active', ?, ?, ?, ?)
                """,
                (
                    call_id,
                    direction,
                    customer_phone,
                    active_language,
                    json.dumps([active_language]),
                    1 if recording_permitted else 0,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO leads (
                    id, call_id, customer_phone, customer_name, revisions_json, updated_at
                ) VALUES (?, ?, ?, ?, '[]', ?)
                """,
                (lead_id, call_id, customer_phone, customer_name, now),
            )
        return self.get_call(call_id)  # type: ignore[return-value]

    def get_prior_customer_context(self, customer_phone: str, exclude_call_id: str | None = None) -> dict[str, Any] | None:
        """Retrieve latest known shopper profile for a returning customer across interactions."""
        with self._connect() as conn:
            query = """
                SELECT l.*, c.active_language, c.qualification_status, c.summary, c.created_at AS last_call_at
                FROM leads l
                JOIN calls c ON c.id = l.call_id
                WHERE l.customer_phone = ?
            """
            params: list[Any] = [customer_phone]
            if exclude_call_id:
                query += " AND l.call_id != ?"
                params.append(exclude_call_id)
            query += " ORDER BY c.created_at DESC LIMIT 1"
            row = conn.execute(query, params).fetchone()
            return dict(row) if row else None

    def add_turn(
        self,
        call_id: str,
        speaker: str,
        language: str,
        text: str,
        intent: str | None = None,
        event_type: str = "normal",
        interrupted: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO turns (
                    call_id, speaker, language, text, intent, event_type,
                    interrupted, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    call_id,
                    speaker,
                    language,
                    text,
                    intent,
                    event_type,
                    1 if interrupted else 0,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM turns WHERE id = ?", (cur.lastrowid,)).fetchone()
        return self._decode_turn(dict(row))

    def update_call(self, call_id: str, **fields: Any) -> dict[str, Any] | None:
        if not fields:
            return self.get_call(call_id)
        allowed = {
            "status",
            "active_language",
            "languages_used_json",
            "silence_retries",
            "unclear_retries",
            "interruption_count",
            "duration_sec",
            "qualification_status",
            "qualification_score",
            "next_action",
            "failure_reason",
            "summary",
            "recording_permitted",
            "audio_filename",
            "pending_clarification_json",
            "sentiment",
            "ended_at",
        }
        updates = [f"{k} = ?" for k in fields if k in allowed]
        values = [fields[k] for k in fields if k in allowed]
        if not updates:
            return self.get_call(call_id)
        values.append(call_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE calls SET {', '.join(updates)} WHERE id = ?", values)
        return self.get_call(call_id)

    def update_lead(self, call_id: str, **fields: Any) -> dict[str, Any] | None:
        allowed = {
            "customer_name",
            "requirement",
            "requirement_label",
            "budget_raw",
            "budget_inr",
            "interest_level",
            "preferred_callback_time",
            "revisions_json",
        }
        updates = [f"{k} = ?" for k in fields if k in allowed]
        values = [fields[k] for k in fields if k in allowed]
        if not updates:
            return self.get_lead(call_id)
        updates.append("updated_at = ?")
        values.append(utc_now_iso())
        values.append(call_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE leads SET {', '.join(updates)} WHERE call_id = ?", values)
        return self.get_lead(call_id)

    def get_lead(self, call_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM leads WHERE call_id = ?", (call_id,)).fetchone()
            if not row:
                return None
            data = dict(row)
            data["revisions"] = json.loads(data.pop("revisions_json") or "[]")
            return data

    def get_call(self, call_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
            if not row:
                return None
            call = self._decode_call(dict(row))
            call["lead"] = self.get_lead(call_id)
            turn_rows = conn.execute(
                "SELECT * FROM turns WHERE call_id = ? ORDER BY id ASC", (call_id,)
            ).fetchall()
            call["turns"] = [self._decode_turn(dict(t)) for t in turn_rows]
            return call

    def list_calls(
        self,
        status: str | None = None,
        qualification_status: str | None = None,
        direction: str | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT c.*, l.customer_name, l.requirement, l.requirement_label,
                   l.budget_raw, l.budget_inr, l.interest_level,
                   l.preferred_callback_time, l.revisions_json
            FROM calls c
            LEFT JOIN leads l ON l.call_id = c.id
            WHERE 1=1
        """
        params: list[Any] = []
        if status:
            query += " AND c.status = ?"
            params.append(status)
        if qualification_status:
            query += " AND c.qualification_status = ?"
            params.append(qualification_status)
        if direction:
            query += " AND c.direction = ?"
            params.append(direction)
        if search:
            like = f"%{search}%"
            query += " AND (c.id LIKE ? OR c.customer_phone LIKE ? OR l.customer_name LIKE ? OR l.requirement_label LIKE ?)"
            params.extend([like, like, like, like])
        query += " ORDER BY c.created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            raw = dict(row)
            call = self._decode_call(raw)
            call["lead"] = {
                "customer_name": raw.get("customer_name"),
                "requirement": raw.get("requirement"),
                "requirement_label": raw.get("requirement_label"),
                "budget_raw": raw.get("budget_raw"),
                "budget_inr": raw.get("budget_inr"),
                "interest_level": raw.get("interest_level"),
                "preferred_callback_time": raw.get("preferred_callback_time"),
                "revisions": json.loads(raw.get("revisions_json") or "[]"),
            }
            results.append(call)
        return results

    def get_analytics(self) -> dict[str, Any]:
        with self._connect() as conn:
            calls = [self._decode_call(dict(r)) for r in conn.execute("SELECT * FROM calls").fetchall()]
            leads = [dict(r) for r in conn.execute("SELECT * FROM leads").fetchall()]
        total = len(calls)
        completed = sum(1 for c in calls if c["status"] == "completed")
        failed = sum(1 for c in calls if c["status"] == "failed")
        active = sum(1 for c in calls if c["status"] == "active")
        inbound = sum(1 for c in calls if c["direction"] == "inbound")
        outbound = sum(1 for c in calls if c["direction"] == "outbound")
        avg_duration = round(sum(c["duration_sec"] for c in calls) / total, 1) if total else 0.0
        qualified_count = sum(
            1 for c in calls if c["qualification_status"] in ("Qualified (Hot)", "Follow-Up (Warm)")
        )
        qualification_rate = round((qualified_count / total) * 100, 1) if total else 0.0

        qual_breakdown: dict[str, int] = {}
        failure_breakdown: dict[str, int] = {}
        language_breakdown: dict[str, int] = {"en": 0, "ta": 0, "hi": 0, "multilingual_switched": 0}
        product_breakdown: dict[str, int] = {}
        total_interruptions = 0

        for c in calls:
            q = c["qualification_status"] or "Pending"
            qual_breakdown[q] = qual_breakdown.get(q, 0) + 1
            if c.get("failure_reason"):
                fr = c["failure_reason"]
                failure_breakdown[fr] = failure_breakdown.get(fr, 0) + 1
            langs = c.get("languages_used", [])
            for l in langs:
                if l in language_breakdown:
                    language_breakdown[l] += 1
            if len(langs) > 1:
                language_breakdown["multilingual_switched"] += 1
            total_interruptions += c.get("interruption_count", 0)

        for l in leads:
            prod = l.get("requirement_label") or "Unspecified"
            product_breakdown[prod] = product_breakdown.get(prod, 0) + 1

        return {
            "total_calls": total,
            "active_calls": active,
            "completed_calls": completed,
            "failed_calls": failed,
            "inbound_calls": inbound,
            "outbound_calls": outbound,
            "avg_duration_sec": avg_duration,
            "qualification_rate_pct": qualification_rate,
            "total_interruptions": total_interruptions,
            "qualification_breakdown": qual_breakdown,
            "failure_reasons": failure_breakdown,
            "language_breakdown": language_breakdown,
            "product_breakdown": product_breakdown,
        }

    def export_calls_csv(self) -> str:
        calls = self.list_calls(limit=1000)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Call ID",
                "Direction",
                "Phone",
                "Status",
                "Duration (s)",
                "Languages Used",
                "Shopper Name",
                "Category",
                "Budget",
                "Budget INR",
                "Interest Level",
                "Delivery / Callback Slot",
                "Qualification Status",
                "Score",
                "Next Action",
                "Failure Reason",
                "Interruptions",
                "Summary",
                "Created At",
            ]
        )
        for c in calls:
            lead = c.get("lead") or {}
            writer.writerow(
                [
                    c["id"],
                    c["direction"],
                    c["customer_phone"],
                    c["status"],
                    c["duration_sec"],
                    ",".join(c.get("languages_used", [])),
                    lead.get("customer_name") or "",
                    lead.get("requirement_label") or lead.get("requirement") or "",
                    lead.get("budget_raw") or "",
                    lead.get("budget_inr") or "",
                    lead.get("interest_level") or "",
                    lead.get("preferred_callback_time") or "",
                    c["qualification_status"],
                    c["qualification_score"],
                    c["next_action"],
                    c.get("failure_reason") or "",
                    c.get("interruption_count", 0),
                    c.get("summary") or "",
                    c["created_at"],
                ]
            )
        return buf.getvalue()

    @staticmethod
    def _decode_call(row: dict[str, Any]) -> dict[str, Any]:
        row["languages_used"] = json.loads(row.pop("languages_used_json", '["en"]') or '["en"]')
        row["recording_permitted"] = bool(row.get("recording_permitted"))
        pending = row.pop("pending_clarification_json", None)
        row["pending_clarification"] = json.loads(pending) if pending else None
        return row

    @staticmethod
    def _decode_turn(row: dict[str, Any]) -> dict[str, Any]:
        row["interrupted"] = bool(row.get("interrupted"))
        meta = row.pop("metadata_json", None)
        row["metadata"] = json.loads(meta) if meta else {}
        return row
