"""
SMARTSTEP CARE - Real Python Functions for Specialized AI Agents
Every function here interacts with local SQLite or the clearly labeled
SmartStep footwear demo simulator. No fake actions, no RAG, no embeddings.
"""

import re
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional

from database import get_connection

_SCENARIO_LOCK = threading.Lock()
_ACTIVE_DEMO_SCENARIO = "normal_walking"

DEMO_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "normal_walking": {
        "scenario_id": "normal_walking",
        "scenario_label": "Normal Walking",
        "is_simulated": True,
        "source_notice": "Simulated Demo Mode (no physical hardware connected)",
        "front_distance_cm": 240,
        "left_distance_cm": 185,
        "right_distance_cm": 190,
        "pressure_status": "Balanced Footstep",
        "motion_status": "Steady Walking",
        "battery_percent": 84,
        "safety_status": "Safe - Clear Path",
        "alert_level": "safe",
        "guidance": "Path is clear in all directions. Continue walking at a comfortable pace.",
    },
    "front_obstacle": {
        "scenario_id": "front_obstacle",
        "scenario_label": "Front Obstacle",
        "is_simulated": True,
        "source_notice": "Simulated Demo Mode (no physical hardware connected)",
        "front_distance_cm": 38,
        "left_distance_cm": 160,
        "right_distance_cm": 175,
        "pressure_status": "Heel Strike",
        "motion_status": "Slowing Down",
        "battery_percent": 82,
        "safety_status": "Caution - Obstacle Ahead",
        "alert_level": "warning",
        "guidance": "An obstacle is detected 38 cm ahead. Please pause and check your path before stepping forward.",
    },
    "left_obstacle": {
        "scenario_id": "left_obstacle",
        "scenario_label": "Left Obstacle",
        "is_simulated": True,
        "source_notice": "Simulated Demo Mode (no physical hardware connected)",
        "front_distance_cm": 195,
        "left_distance_cm": 32,
        "right_distance_cm": 180,
        "pressure_status": "Midfoot Shift Right",
        "motion_status": "Walking Slowly",
        "battery_percent": 81,
        "safety_status": "Warning - Obstacle on Left",
        "alert_level": "warning",
        "guidance": "An obstacle is detected 32 cm to your left. Keep slightly to the right if clear.",
    },
    "right_obstacle": {
        "scenario_id": "right_obstacle",
        "scenario_label": "Right Obstacle",
        "is_simulated": True,
        "source_notice": "Simulated Demo Mode (no physical hardware connected)",
        "front_distance_cm": 200,
        "left_distance_cm": 175,
        "right_distance_cm": 29,
        "pressure_status": "Midfoot Shift Left",
        "motion_status": "Walking Slowly",
        "battery_percent": 80,
        "safety_status": "Warning - Obstacle on Right",
        "alert_level": "warning",
        "guidance": "An obstacle is detected 29 cm to your right. Step carefully toward the clear left side.",
    },
    "low_battery": {
        "scenario_id": "low_battery",
        "scenario_label": "Low Battery",
        "is_simulated": True,
        "source_notice": "Simulated Demo Mode (no physical hardware connected)",
        "front_distance_cm": 210,
        "left_distance_cm": 180,
        "right_distance_cm": 180,
        "pressure_status": "Standing Still",
        "motion_status": "Stationary",
        "battery_percent": 12,
        "safety_status": "Attention - Low Battery",
        "alert_level": "critical",
        "guidance": "Simulated shoe battery is at 12%. Charge your SmartStep footwear before your next outdoor walk.",
    },
}


def set_demo_scenario(scenario_id: str) -> Dict[str, Any]:
    """Update the active simulated footwear demo scenario."""
    global _ACTIVE_DEMO_SCENARIO
    key = (scenario_id or "").strip().lower()
    if key not in DEMO_SCENARIOS:
        return {
            "success": False,
            "error": f"Unknown demo scenario '{scenario_id}'. Valid options: {', '.join(DEMO_SCENARIOS.keys())}.",
        }
    with _SCENARIO_LOCK:
        _ACTIVE_DEMO_SCENARIO = key
    data = dict(DEMO_SCENARIOS[key])
    data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {"success": True, "sensor_data": data}


def get_active_demo_scenario_id() -> str:
    with _SCENARIO_LOCK:
        return _ACTIVE_DEMO_SCENARIO


def _extract_keywords(text: str) -> List[str]:
    stop_words = {
        "a", "an", "the", "my", "your", "i", "me", "we", "is", "are", "was", "were",
        "did", "do", "does", "have", "has", "had", "put", "where", "what", "when",
        "which", "who", "how", "about", "for", "to", "in", "on", "at", "of", "with",
        "task", "tasks", "routine", "note", "notes", "reminder", "remember", "please",
        "can", "you", "find", "check", "tell", "mark", "completed", "complete", "done",
        "finished", "finish",
    }
    words = re.findall(r"[a-zA-Z0-9]+", (text or "").lower())
    filtered = [w for w in words if w not in stop_words and len(w) > 1]
    return filtered if filtered else words


# ==============================================================================
# 1. DAILY ROUTINE FUNCTIONS
# ==============================================================================


def add_task(title: str, scheduled_time: str = "Anytime", notes: str = "") -> Dict[str, Any]:
    """Create a new daily routine task in SQLite and record it in task_history."""
    clean_title = (title or "").strip()
    if not clean_title:
        return {"success": False, "error": "Task title cannot be empty."}

    clean_time = (scheduled_time or "").strip() or "Anytime"
    clean_notes = (notes or "").strip()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO tasks (title, scheduled_time, status, notes, created_at, updated_at)
            VALUES (?, ?, 'pending', ?, ?, ?)
            """,
            (clean_title, clean_time, clean_notes, now, now),
        )
        task_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO task_history (task_id, task_title, action, details, timestamp)
            VALUES (?, ?, 'created', ?, ?)
            """,
            (task_id, clean_title, f"Scheduled for {clean_time}", now),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()

    return {
        "success": True,
        "message": f"Task '{clean_title}' added for {clean_time}.",
        "task": dict(row),
    }


def get_tasks(status: str = "all") -> Dict[str, Any]:
    """Retrieve daily routine tasks, optionally filtered by 'pending' or 'completed'."""
    normalized = (status or "all").strip().lower()
    with get_connection() as conn:
        if normalized in ("pending", "completed"):
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY id ASC", (normalized,)
            ).fetchall()
        else:
            normalized = "all"
            rows = conn.execute("SELECT * FROM tasks ORDER BY id ASC").fetchall()

        counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed
            FROM tasks
            """
        ).fetchone()

    tasks_list = [dict(r) for r in rows]
    return {
        "success": True,
        "filter": normalized,
        "count": len(tasks_list),
        "summary": {
            "total": counts["total"] or 0,
            "pending": counts["pending"] or 0,
            "completed": counts["completed"] or 0,
        },
        "tasks": tasks_list,
    }


def search_task(query: str, status_filter: str = "all") -> Dict[str, Any]:
    """Search tasks by keyword match in title or notes."""
    clean_query = (query or "").strip()
    if not clean_query:
        return {"success": False, "error": "Please provide a search term.", "matches": []}

    keywords = _extract_keywords(clean_query)
    with get_connection() as conn:
        if status_filter in ("pending", "completed"):
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY id ASC", (status_filter,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks ORDER BY id ASC").fetchall()

    matches: List[Dict[str, Any]] = []
    lower_query = clean_query.lower()
    for row in rows:
        item = dict(row)
        haystack = f"{item['title']} {item['notes']}".lower()
        if lower_query in haystack:
            item["match_score"] = 100
            matches.append(item)
            continue
        score = sum(1 for kw in keywords if kw in haystack)
        if score > 0:
            item["match_score"] = score
            matches.append(item)

    matches.sort(key=lambda x: (-x["match_score"], x["id"]))
    return {
        "success": True,
        "query": clean_query,
        "match_count": len(matches),
        "matches": matches,
    }


def complete_task(task_id: int) -> Dict[str, Any]:
    """Mark a specific task ID as completed in SQLite and record task_history."""
    try:
        tid = int(task_id)
    except (TypeError, ValueError):
        return {"success": False, "error": "A valid numeric task_id is required."}

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        if not row:
            return {"success": False, "error": f"No task found with ID {tid}."}

        if row["status"] == "completed":
            return {
                "success": True,
                "already_completed": True,
                "message": f"Task '{row['title']}' was already marked completed.",
                "task": dict(row),
            }

        conn.execute(
            "UPDATE tasks SET status = 'completed', updated_at = ? WHERE id = ?",
            (now, tid),
        )
        conn.execute(
            """
            INSERT INTO task_history (task_id, task_title, action, details, timestamp)
            VALUES (?, ?, 'completed', ?, ?)
            """,
            (tid, row["title"], "Marked as completed", now),
        )
        updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()

    return {
        "success": True,
        "already_completed": False,
        "message": f"Task '{updated['title']}' marked as completed.",
        "task": dict(updated),
    }


def update_task(
    task_id: int,
    title: Optional[str] = None,
    scheduled_time: Optional[str] = None,
    status: Optional[str] = None,
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """Update fields of an existing task in SQLite."""
    try:
        tid = int(task_id)
    except (TypeError, ValueError):
        return {"success": False, "error": "A valid numeric task_id is required."}

    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        if not existing:
            return {"success": False, "error": f"No task found with ID {tid}."}

        new_title = title.strip() if isinstance(title, str) and title.strip() else existing["title"]
        new_time = (
            scheduled_time.strip()
            if isinstance(scheduled_time, str) and scheduled_time.strip()
            else existing["scheduled_time"]
        )
        new_notes = notes.strip() if isinstance(notes, str) else existing["notes"]
        new_status = existing["status"]
        if isinstance(status, str) and status.strip().lower() in ("pending", "completed"):
            new_status = status.strip().lower()

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            UPDATE tasks
            SET title = ?, scheduled_time = ?, status = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_title, new_time, new_status, new_notes, now, tid),
        )
        action_name = "reopened" if (existing["status"] == "completed" and new_status == "pending") else "updated"
        conn.execute(
            """
            INSERT INTO task_history (task_id, task_title, action, details, timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (tid, new_title, action_name, f"Time: {new_time}, Status: {new_status}", now),
        )
        updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()

    return {
        "success": True,
        "message": f"Task '{updated['title']}' updated successfully.",
        "task": dict(updated),
    }


def delete_task(task_id: int) -> Dict[str, Any]:
    """Delete a task from SQLite and log the deletion in task_history."""
    try:
        tid = int(task_id)
    except (TypeError, ValueError):
        return {"success": False, "error": "A valid numeric task_id is required."}

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        if not existing:
            return {"success": False, "error": f"No task found with ID {tid}."}

        conn.execute("DELETE FROM tasks WHERE id = ?", (tid,))
        conn.execute(
            """
            INSERT INTO task_history (task_id, task_title, action, details, timestamp)
            VALUES (?, ?, 'deleted', ?, ?)
            """,
            (tid, existing["title"], "Removed from daily routine", now),
        )

    return {
        "success": True,
        "message": f"Task '{existing['title']}' was deleted.",
        "deleted_task": dict(existing),
    }


# ==============================================================================
# 2. PERSONAL MEMORY FUNCTIONS
# ==============================================================================


def save_note(title: str, content: str, category: str = "personal") -> Dict[str, Any]:
    """Save a personal memory note or reminder to SQLite."""
    clean_content = (content or "").strip()
    clean_title = (title or "").strip() or "Personal Note"
    if not clean_content:
        return {"success": False, "error": "Note content cannot be empty."}

    clean_category = (category or "personal").strip().lower() or "personal"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO personal_notes (title, content, category, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (clean_title, clean_content, clean_category, now),
        )
        note_id = cur.lastrowid
        row = conn.execute("SELECT * FROM personal_notes WHERE id = ?", (note_id,)).fetchone()

    return {
        "success": True,
        "message": f"Saved memory note: '{clean_title}'.",
        "note": dict(row),
    }


def search_notes(query: str) -> Dict[str, Any]:
    """Search previously saved personal notes in SQLite using keyword matching."""
    clean_query = (query or "").strip()
    if not clean_query:
        return {"success": False, "error": "Search query cannot be empty.", "notes": []}

    keywords = _extract_keywords(clean_query)
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM personal_notes ORDER BY id DESC").fetchall()

    matches: List[Dict[str, Any]] = []
    lower_query = clean_query.lower()
    for row in rows:
        item = dict(row)
        haystack = f"{item['title']} {item['content']} {item['category']}".lower()
        if lower_query in haystack:
            item["match_score"] = 100
            matches.append(item)
            continue
        score = sum(1 for kw in keywords if kw in haystack)
        if score > 0:
            item["match_score"] = score
            matches.append(item)

    matches.sort(key=lambda x: (-x["match_score"], -x["id"]))
    return {
        "success": True,
        "query": clean_query,
        "match_count": len(matches),
        "notes": matches,
    }


def get_all_notes() -> Dict[str, Any]:
    """Return all personal memory notes stored in SQLite."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM personal_notes ORDER BY id DESC").fetchall()
    notes_list = [dict(r) for r in rows]
    return {
        "success": True,
        "count": len(notes_list),
        "notes": notes_list,
    }


def delete_note(note_id: int) -> Dict[str, Any]:
    """Delete a saved personal memory note by ID."""
    try:
        nid = int(note_id)
    except (TypeError, ValueError):
        return {"success": False, "error": "A valid numeric note_id is required."}

    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM personal_notes WHERE id = ?", (nid,)).fetchone()
        if not existing:
            return {"success": False, "error": f"No memory note found with ID {nid}."}
        conn.execute("DELETE FROM personal_notes WHERE id = ?", (nid,))

    return {
        "success": True,
        "message": f"Deleted memory note '{existing['title']}'.",
        "deleted_note": dict(existing),
    }


# ==============================================================================
# 3. SMARTSTEP SAFETY & FOOTWEAR DEMO FUNCTIONS
# ==============================================================================


def get_demo_sensor_data(scenario: Optional[str] = None) -> Dict[str, Any]:
    """Return simulated SmartStep footwear sensor readings for demo mode."""
    target = (scenario or "").strip().lower() or get_active_demo_scenario_id()
    if target not in DEMO_SCENARIOS:
        target = get_active_demo_scenario_id()

    data = dict(DEMO_SCENARIOS[target])
    data["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {
        "success": True,
        "simulated": True,
        "disclaimer": "These readings come from Simulated Demo Mode, not physical SmartStep hardware.",
        "sensor_data": data,
    }


def analyze_obstacle_status(scenario: Optional[str] = None) -> Dict[str, Any]:
    """Analyze the simulated obstacle distances and battery status to provide safety guidance."""
    sensor_resp = get_demo_sensor_data(scenario)
    s = sensor_resp["sensor_data"]

    warnings: List[str] = []
    if s["front_distance_cm"] < 60:
        warnings.append(f"Front obstacle close at {s['front_distance_cm']} cm. Pause and check ahead.")
    if s["left_distance_cm"] < 50:
        warnings.append(f"Left obstacle close at {s['left_distance_cm']} cm. Keep clear on the left.")
    if s["right_distance_cm"] < 50:
        warnings.append(f"Right obstacle close at {s['right_distance_cm']} cm. Keep clear on the right.")
    if s["battery_percent"] <= 20:
        warnings.append(f"Battery is low ({s['battery_percent']}%). Recharge the footwear soon.")

    overall = "Safe" if not warnings else "Attention Needed"
    return {
        "success": True,
        "simulated": True,
        "disclaimer": "Analysis based on Simulated Demo Mode readings (not real hardware).",
        "scenario_label": s["scenario_label"],
        "overall_assessment": overall,
        "safety_status": s["safety_status"],
        "warnings": warnings,
        "recommendation": s["guidance"],
        "readings": {
            "front_distance_cm": s["front_distance_cm"],
            "left_distance_cm": s["left_distance_cm"],
            "right_distance_cm": s["right_distance_cm"],
            "pressure_status": s["pressure_status"],
            "motion_status": s["motion_status"],
            "battery_percent": s["battery_percent"],
        },
    }


def explain_safety_alert(alert_type: Optional[str] = None) -> Dict[str, Any]:
    """Provide clear, beginner-friendly explanations of SmartStep footwear safety alerts and sensors."""
    topic = (alert_type or "general").strip().lower()
    explanations = {
        "front": (
            "Front Obstacle Alert: Activated when the front ultrasonic sensor detects an object "
            "closer than 60 centimeters. The shoe vibrates gently at the toe and warns you to slow down."
        ),
        "left": (
            "Left Obstacle Alert: Activated when the left side sensor detects an obstacle closer "
            "than 50 centimeters, helping you avoid walls, curbs, or furniture on your left."
        ),
        "right": (
            "Right Obstacle Alert: Activated when the right side sensor detects an obstacle closer "
            "than 50 centimeters, guiding you away from hazards on your right."
        ),
        "battery": (
            "Low Battery Alert: Triggered when footwear battery drops to 20 percent or below so you "
            "remember to charge your SmartStep shoes before walking outdoors."
        ),
        "pressure": (
            "Sole Pressure Monitoring: Pressure sensors inside the insole track whether weight is "
            "balanced, on the heel, or shifted during a step to detect walking stability."
        ),
        "motion": (
            "Motion Sensor: Tracks whether you are walking steadily, slowing down, or standing still "
            "to match obstacle alert sensitivity to your movement."
        ),
    }

    matched = [text for key, text in explanations.items() if key in topic]
    if not matched:
        matched = list(explanations.values())

    return {
        "success": True,
        "topic": topic,
        "explanations": matched,
        "note": "In this web project, SmartStep footwear readings are shown in Simulated Demo Mode.",
    }


# ==============================================================================
# GEMINI FUNCTION DECLARATIONS & DISPATCH MAP
# ==============================================================================

DAILY_ROUTINE_TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "add_task",
                "description": "Create a new daily routine task in the user's SQLite task list.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "title": {"type": "STRING", "description": "Short task name, e.g., 'Have breakfast'."},
                        "scheduled_time": {"type": "STRING", "description": "Scheduled time, e.g., '08:00 AM'."},
                        "notes": {"type": "STRING", "description": "Optional helpful details about the task."},
                    },
                    "required": ["title"],
                },
            },
            {
                "name": "get_tasks",
                "description": "Retrieve the user's daily tasks filtered by 'all', 'pending', or 'completed'.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "status": {
                            "type": "STRING",
                            "description": "Filter status: 'all', 'pending', or 'completed'.",
                        }
                    },
                },
            },
            {
                "name": "search_task",
                "description": "Search the user's daily tasks by keyword before completing, updating, or deleting.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Keyword or task title to search for."},
                        "status_filter": {
                            "type": "STRING",
                            "description": "Optional status filter: 'all', 'pending', or 'completed'.",
                        },
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "complete_task",
                "description": "Mark one specific task as completed by its numeric task_id. Never call for all tasks at once.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "task_id": {"type": "INTEGER", "description": "Numeric ID of the single task to complete."}
                    },
                    "required": ["task_id"],
                },
            },
            {
                "name": "update_task",
                "description": "Update an existing task's title, scheduled_time, status, or notes by task_id.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "task_id": {"type": "INTEGER", "description": "Numeric ID of the task to update."},
                        "title": {"type": "STRING", "description": "Updated task title."},
                        "scheduled_time": {"type": "STRING", "description": "Updated time, e.g., '09:00 AM'."},
                        "status": {"type": "STRING", "description": "New status: 'pending' or 'completed'."},
                        "notes": {"type": "STRING", "description": "Updated task notes."},
                    },
                    "required": ["task_id"],
                },
            },
            {
                "name": "delete_task",
                "description": "Delete a specific task from the daily routine by numeric task_id.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "task_id": {"type": "INTEGER", "description": "Numeric ID of the task to delete."}
                    },
                    "required": ["task_id"],
                },
            },
        ]
    }
]

MEMORY_TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "save_note",
                "description": "Save an important personal note, object location, or reminder into SQLite.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "title": {"type": "STRING", "description": "Short label such as 'House Keys' or 'Doctor Note'."},
                        "content": {"type": "STRING", "description": "Exact information the user wants remembered."},
                        "category": {
                            "type": "STRING",
                            "description": "Category such as 'object', 'reminder', or 'personal'.",
                        },
                    },
                    "required": ["title", "content"],
                },
            },
            {
                "name": "search_notes",
                "description": "Search previously saved personal memory notes in SQLite.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Keywords to search in saved notes."}
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "get_all_notes",
                "description": "Retrieve all saved personal memory notes from SQLite.",
                "parameters": {"type": "OBJECT", "properties": {}},
            },
            {
                "name": "delete_note",
                "description": "Delete a saved memory note by its numeric note_id.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "note_id": {"type": "INTEGER", "description": "Numeric ID of the note to delete."}
                    },
                    "required": ["note_id"],
                },
            },
        ]
    }
]

SAFETY_TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "get_demo_sensor_data",
                "description": "Read the current simulated SmartStep footwear sensor data (front, left, right distance, pressure, motion, battery, safety status).",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "scenario": {
                            "type": "STRING",
                            "description": "Optional demo scenario ID: normal_walking, front_obstacle, left_obstacle, right_obstacle, or low_battery.",
                        }
                    },
                },
            },
            {
                "name": "analyze_obstacle_status",
                "description": "Analyze current simulated footwear obstacle distances and battery level to produce safety guidance.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "scenario": {
                            "type": "STRING",
                            "description": "Optional demo scenario ID to analyze.",
                        }
                    },
                },
            },
            {
                "name": "explain_safety_alert",
                "description": "Explain how SmartStep ultrasonic sensors, pressure pads, motion tracking, and safety alerts work.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "alert_type": {
                            "type": "STRING",
                            "description": "Optional topic: front, left, right, battery, pressure, motion, or general.",
                        }
                    },
                },
            },
        ]
    }
]

PYTHON_FUNCTION_REGISTRY = {
    "add_task": add_task,
    "get_tasks": get_tasks,
    "search_task": search_task,
    "complete_task": complete_task,
    "update_task": update_task,
    "delete_task": delete_task,
    "save_note": save_note,
    "search_notes": search_notes,
    "get_all_notes": get_all_notes,
    "delete_note": delete_note,
    "get_demo_sensor_data": get_demo_sensor_data,
    "analyze_obstacle_status": analyze_obstacle_status,
    "explain_safety_alert": explain_safety_alert,
}
