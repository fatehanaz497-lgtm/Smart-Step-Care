"""
SMARTSTEP CARE - Python Web Server & API Entry Point
Tagline: Sense. Remember. Move Safely.

Run with: python3 app.py
Serves the accessible web interface and handles all multi-agent AI requests,
SQLite database operations, and SmartStep footwear demo endpoints.
"""

import json
import mimetypes
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict
from urllib.parse import parse_qs, urlparse

from agents import SupervisorAgent
from database import (
    clear_agent_logs,
    get_recent_agent_logs,
    get_task_history,
    init_db,
)
from tools import (
    DEMO_SCENARIOS,
    add_task,
    complete_task,
    delete_note,
    delete_task,
    get_all_notes,
    get_demo_sensor_data,
    get_tasks,
    save_note,
    set_demo_scenario,
    update_task,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST = "0.0.0.0"
PORT = int(os.environ.get("SMARTSTEP_PORT", "3000"))

supervisor = SupervisorAgent()


def load_local_env() -> None:
    """Load key=value pairs from .env if present without external libraries."""
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.isfile(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def build_app_state() -> Dict[str, Any]:
    """Assemble the full application state from SQLite and demo simulator."""
    tasks_info = get_tasks("all")
    notes_info = get_all_notes()
    sensor_info = get_demo_sensor_data()
    return {
        "tasks": tasks_info["tasks"],
        "task_summary": tasks_info["summary"],
        "notes": notes_info["notes"],
        "task_history": get_task_history(25),
        "footwear": sensor_info["sensor_data"],
        "scenarios": [
            {"id": key, "label": val["scenario_label"], "alert_level": val["alert_level"]}
            for key, val in DEMO_SCENARIOS.items()
        ],
        "agent_logs": get_recent_agent_logs(60),
    }


class SmartStepHandler(BaseHTTPRequestHandler):
    server_version = "SmartStepCarePython/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output clean and readable
        print(f"[SmartStep] {self.address_string()} - {format % args}")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        if not raw.strip():
            return {}
        return json.loads(raw)

    def _serve_file(self, rel_path: str) -> None:
        safe_rel = os.path.normpath(rel_path).lstrip(os.sep)
        full_path = os.path.abspath(os.path.join(BASE_DIR, safe_rel))
        if not full_path.startswith(BASE_DIR) or not os.path.isfile(full_path):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        mime_type, _ = mimetypes.guess_type(full_path)
        if full_path.endswith(".css"):
            mime_type = "text/css; charset=utf-8"
        elif full_path.endswith(".js"):
            mime_type = "application/javascript; charset=utf-8"
        elif full_path.endswith(".html"):
            mime_type = "text/html; charset=utf-8"
        elif not mime_type:
            mime_type = "application/octet-stream"

        with open(full_path, "rb") as fh:
            content = fh.read()

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._serve_file("index.html")
            return
        if path.startswith("/static/") or path.startswith("/src/assets/"):
            self._serve_file(path.lstrip("/"))
            return

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "app": "SMARTSTEP CARE"})
            return

        if path == "/api/state":
            self._send_json(HTTPStatus.OK, {"success": True, "state": build_app_state()})
            return

        if path == "/api/tasks":
            qs = parse_qs(parsed.query)
            status_filter = qs.get("status", ["all"])[0]
            self._send_json(HTTPStatus.OK, get_tasks(status_filter))
            return

        if path == "/api/notes":
            self._send_json(HTTPStatus.OK, get_all_notes())
            return

        if path == "/api/footwear":
            self._send_json(HTTPStatus.OK, get_demo_sensor_data())
            return

        if path == "/api/activity":
            self._send_json(HTTPStatus.OK, {"success": True, "logs": get_recent_agent_logs(60)})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except json.JSONDecodeError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"success": False, "error": "Invalid JSON body."})
            return

        if path == "/api/chat":
            message = body.get("message", "")
            history = body.get("history", [])
            result = supervisor.handle_message(message, history)
            status = HTTPStatus.OK if result.get("success") else HTTPStatus.BAD_REQUEST
            if result.get("error", "").startswith("GEMINI_API_KEY") or "API" in result.get("error", ""):
                status = HTTPStatus.BAD_GATEWAY if not result.get("success") else HTTPStatus.OK
            result["state"] = build_app_state()
            self._send_json(status, result)
            return

        if path == "/api/tasks":
            res = add_task(
                title=body.get("title", ""),
                scheduled_time=body.get("scheduled_time", "Anytime"),
                notes=body.get("notes", ""),
            )
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.CREATED if res["success"] else HTTPStatus.BAD_REQUEST, res)
            return

        if path == "/api/notes":
            res = save_note(
                title=body.get("title", ""),
                content=body.get("content", ""),
                category=body.get("category", "personal"),
            )
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.CREATED if res["success"] else HTTPStatus.BAD_REQUEST, res)
            return

        if path == "/api/footwear/scenario":
            res = set_demo_scenario(body.get("scenario_id", ""))
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.OK if res["success"] else HTTPStatus.BAD_REQUEST, res)
            return

        m_complete = re.match(r"^/api/tasks/(\d+)/complete$", path)
        if m_complete:
            task_id = int(m_complete.group(1))
            res = complete_task(task_id)
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.OK if res["success"] else HTTPStatus.NOT_FOUND, res)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"success": False, "error": "Endpoint not found."})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except json.JSONDecodeError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"success": False, "error": "Invalid JSON body."})
            return

        m_task = re.match(r"^/api/tasks/(\d+)$", path)
        if m_task:
            task_id = int(m_task.group(1))
            res = update_task(
                task_id=task_id,
                title=body.get("title"),
                scheduled_time=body.get("scheduled_time"),
                status=body.get("status"),
                notes=body.get("notes"),
            )
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.OK if res["success"] else HTTPStatus.NOT_FOUND, res)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"success": False, "error": "Endpoint not found."})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        m_task = re.match(r"^/api/tasks/(\d+)$", path)
        if m_task:
            res = delete_task(int(m_task.group(1)))
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.OK if res["success"] else HTTPStatus.NOT_FOUND, res)
            return

        m_note = re.match(r"^/api/notes/(\d+)$", path)
        if m_note:
            res = delete_note(int(m_note.group(1)))
            res["state"] = build_app_state()
            self._send_json(HTTPStatus.OK if res["success"] else HTTPStatus.NOT_FOUND, res)
            return

        if path == "/api/activity":
            removed = clear_agent_logs()
            self._send_json(
                HTTPStatus.OK,
                {"success": True, "removed": removed, "state": build_app_state()},
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"success": False, "error": "Endpoint not found."})


def main() -> None:
    load_local_env()
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), SmartStepHandler)
    print(f"SMARTSTEP CARE running at http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down SMARTSTEP CARE server...")
        server.server_close()


if __name__ == "__main__":
    main()
