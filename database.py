"""
SMARTSTEP CARE - SQLite Database Layer
Handles local persistence for daily routine tasks, personal memory notes,
task action history, and real multi-agent execution logs.
"""

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smartstep_care.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables if they do not exist and seed initial starter data once."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                scheduled_time TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed')),
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS personal_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'personal',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS task_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                task_title TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                step_order INTEGER NOT NULL,
                agent_name TEXT NOT NULL,
                action_type TEXT NOT NULL,
                description TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                timestamp TEXT NOT NULL
            );
            """
        )

        # Seed default starter routine tasks only on first run (when tasks and history are both empty)
        task_count = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        history_count = conn.execute("SELECT COUNT(*) FROM task_history").fetchone()[0]
        if task_count == 0 and history_count == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            starter_tasks = [
                ("Wake up", "07:00 AM", "completed", "Morning wake-up check"),
                ("Brush teeth", "07:15 AM", "completed", "Morning hygiene routine"),
                ("Have breakfast", "08:00 AM", "pending", "Balanced morning meal and warm drink"),
                ("Drink water", "09:30 AM", "pending", "One full glass of water"),
                ("Take prescribed medication", "10:00 AM", "pending", "Morning dose with water"),
                ("Go for a walk", "04:30 PM", "pending", "15-minute safe neighborhood walk"),
                ("Attend an appointment", "06:00 PM", "pending", "Evening check-in call"),
                ("Prepare for sleep", "09:30 PM", "pending", "Lock doors and charge SmartStep shoes"),
            ]
            for title, scheduled_time, status, notes in starter_tasks:
                cur = conn.execute(
                    """
                    INSERT INTO tasks (title, scheduled_time, status, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (title, scheduled_time, status, notes, now, now),
                )
                conn.execute(
                    """
                    INSERT INTO task_history (task_id, task_title, action, details, timestamp)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (cur.lastrowid, title, "created", f"Scheduled for {scheduled_time}", now),
                )

        # Seed starter personal memory items only when personal_notes is empty on fresh DB
        note_count = conn.execute("SELECT COUNT(*) FROM personal_notes").fetchone()[0]
        if note_count == 0 and history_count == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            starter_notes = [
                (
                    "Reading Glasses Location",
                    "My reading glasses are in the blue case on the living room side table.",
                    "object",
                ),
                (
                    "Doctor Appointment Contact",
                    "Dr. Anita Rao clinic phone number is 555-0148, located on Maple Street.",
                    "reminder",
                ),
            ]
            for title, content, category in starter_notes:
                conn.execute(
                    """
                    INSERT INTO personal_notes (title, content, category, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (title, content, category, now),
                )


def log_agent_steps(request_id: str, steps: List[Dict[str, Any]]) -> None:
    """Persist actual recorded agent execution steps to SQLite."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        for idx, step in enumerate(steps, start=1):
            conn.execute(
                """
                INSERT INTO agent_logs (request_id, step_order, agent_name, action_type, description, details, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    idx,
                    step.get("agent", "System"),
                    step.get("action_type", "step"),
                    step.get("description", ""),
                    json.dumps(step.get("details", {}), ensure_ascii=False),
                    step.get("timestamp", now),
                ),
            )


def get_recent_agent_logs(limit: int = 50) -> List[Dict[str, Any]]:
    """Return recent real agent execution logs ordered newest-request first."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, request_id, step_order, agent_name, action_type, description, details, timestamp
            FROM agent_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    result: List[Dict[str, Any]] = []
    for row in rows:
        parsed_details: Any = {}
        try:
            parsed_details = json.loads(row["details"]) if row["details"] else {}
        except json.JSONDecodeError:
            parsed_details = {"raw": row["details"]}
        result.append(
            {
                "id": row["id"],
                "request_id": row["request_id"],
                "step_order": row["step_order"],
                "agent": row["agent_name"],
                "action_type": row["action_type"],
                "description": row["description"],
                "details": parsed_details,
                "timestamp": row["timestamp"],
            }
        )
    return result


def clear_agent_logs() -> int:
    """Clear stored agent activity logs."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM agent_logs")
        return cur.rowcount


def get_task_history(limit: int = 30) -> List[Dict[str, Any]]:
    """Fetch recent task history rows."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, task_id, task_title, action, details, timestamp
            FROM task_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
