"""
SMARTSTEP CARE - Multi-Agent AI System
Implements 1 Supervisor Agent and 4 Specialized Agents using Python
and Gemini function calling. Every action logged in Agent Activity reflects
actual functions executed by the backend.
"""

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from database import log_agent_steps
from gemini_client import GeminiAPIError, call_gemini, extract_text_and_calls
from tools import (
    DAILY_ROUTINE_TOOLS,
    MEMORY_TOOLS,
    PYTHON_FUNCTION_REGISTRY,
    SAFETY_TOOLS,
)

UNRELATED_REFUSAL = (
    "Sorry, I can only help with SmartStep Care, your daily routines, "
    "assistive footwear, and related safety features."
)


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _record_step(
    trace: List[Dict[str, Any]],
    agent: str,
    action_type: str,
    description: str,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    trace.append(
        {
            "agent": agent,
            "action_type": action_type,
            "description": description,
            "details": details or {},
            "timestamp": _now_str(),
        }
    )


class BaseSpecializedAgent:
    agent_name: str = "Specialized Agent"
    system_instruction: str = ""
    tools: Optional[List[Dict[str, Any]]] = None
    allowed_functions: List[str] = []

    def run(
        self,
        user_message: str,
        history: List[Dict[str, str]],
        trace: List[Dict[str, Any]],
    ) -> str:
        """Execute the agent with Gemini and real Python function calling."""
        contents: List[Dict[str, Any]] = []
        for turn in history[-6:]:
            role = "user" if turn.get("role") == "user" else "model"
            text = (turn.get("text") or "").strip()
            if text:
                contents.append({"role": role, "parts": [{"text": text}]})

        contents.append({"role": "user", "parts": [{"text": user_message}]})

        # Allow up to 5 tool-calling rounds per user message
        for _ in range(5):
            raw_resp = call_gemini(
                contents=contents,
                system_instruction=self.system_instruction,
                tools=self.tools,
                thinking_level="MINIMAL",
            )
            parsed = extract_text_and_calls(raw_resp)
            function_calls = parsed["function_calls"]

            if not function_calls:
                return parsed["text"] or "I completed your request."

            # Append model turn preserving exact parts (including thought signatures if present)
            contents.append({"role": "model", "parts": parsed["raw_parts"]})

            function_response_parts: List[Dict[str, Any]] = []
            for fc in function_calls:
                fn_name = fc.get("name", "")
                fn_args = fc.get("args") or {}

                if fn_name not in self.allowed_functions or fn_name not in PYTHON_FUNCTION_REGISTRY:
                    result: Dict[str, Any] = {
                        "success": False,
                        "error": f"Function '{fn_name}' is not allowed for {self.agent_name}.",
                    }
                    _record_step(
                        trace,
                        self.agent_name,
                        "function_blocked",
                        f"Blocked unauthorized function '{fn_name}'.",
                        {"args": fn_args},
                    )
                else:
                    _record_step(
                        trace,
                        self.agent_name,
                        "function_call",
                        f"Executed Python function {fn_name}().",
                        {"args": fn_args},
                    )
                    py_fn = PYTHON_FUNCTION_REGISTRY[fn_name]
                    try:
                        result = py_fn(**fn_args)
                    except TypeError as exc:
                        result = {"success": False, "error": f"Invalid arguments for {fn_name}: {exc}"}
                    except Exception as exc:
                        result = {"success": False, "error": f"Error executing {fn_name}: {exc}"}

                    _record_step(
                        trace,
                        self.agent_name,
                        "function_result",
                        self._summarize_result(fn_name, result),
                        {"success": result.get("success", True)},
                    )

                function_response_parts.append(
                    {
                        "functionResponse": {
                            "name": fn_name,
                            "response": result,
                        }
                    }
                )

            contents.append({"role": "user", "parts": function_response_parts})

        return "I processed your request. Please check your dashboard for the latest update."

    @staticmethod
    def _summarize_result(fn_name: str, result: Dict[str, Any]) -> str:
        if not result.get("success", True):
            return f"{fn_name}() failed: {result.get('error', 'Unknown error')}"
        if fn_name == "search_task":
            count = result.get("match_count", 0)
            return f"search_task() found {count} matching task(s)."
        if fn_name == "complete_task":
            return result.get("message", "complete_task() succeeded.")
        if fn_name == "add_task":
            return result.get("message", "add_task() created a new task.")
        if fn_name == "delete_task":
            return result.get("message", "delete_task() removed the task.")
        if fn_name == "update_task":
            return result.get("message", "update_task() updated the task.")
        if fn_name == "get_tasks":
            return f"get_tasks() returned {result.get('count', 0)} task(s)."
        if fn_name == "save_note":
            return result.get("message", "save_note() stored the memory note.")
        if fn_name == "search_notes":
            return f"search_notes() found {result.get('match_count', 0)} matching note(s)."
        if fn_name == "get_all_notes":
            return f"get_all_notes() returned {result.get('count', 0)} note(s)."
        if fn_name == "delete_note":
            return result.get("message", "delete_note() removed the note.")
        if fn_name == "get_demo_sensor_data":
            sd = result.get("sensor_data", {})
            return f"get_demo_sensor_data() read simulated scenario '{sd.get('scenario_label', 'Demo')}'."
        if fn_name == "analyze_obstacle_status":
            return f"analyze_obstacle_status() assessment: {result.get('safety_status', 'Checked')}."
        if fn_name == "explain_safety_alert":
            return "explain_safety_alert() retrieved SmartStep sensor guidance."
        return f"{fn_name}() completed."


class DailyRoutineAgent(BaseSpecializedAgent):
    agent_name = "Daily Routine Agent"
    tools = DAILY_ROUTINE_TOOLS
    allowed_functions = [
        "add_task",
        "get_tasks",
        "search_task",
        "complete_task",
        "update_task",
        "delete_task",
    ]
    system_instruction = (
        "You are the Daily Routine Agent for SmartStep Care, assisting visually impaired users "
        "and people who need gentle help managing daily tasks. Use simple, clear, warm sentences.\n\n"
        "STRICT RULES:\n"
        "1. Always call your Python tools when the user asks to add, view, search, complete, update, or delete tasks.\n"
        "2. When the user says they completed a task (e.g., 'I finished breakfast'), ALWAYS call search_task first.\n"
        "3. If multiple pending tasks match, DO NOT guess or complete all of them. List the matching tasks with their times and ask the user which one they mean.\n"
        "4. If the user says 'I completed everything' or 'mark all tasks done', NEVER mark all tasks completed. Politely explain that you can only mark one specific task at a time and ask which task they completed.\n"
        "5. Never claim a task was added, updated, completed, or deleted unless the Python tool call returned success: true.\n"
        "6. Keep responses short, clear, and easy to hear read aloud."
    )


class MemoryAssistantAgent(BaseSpecializedAgent):
    agent_name = "Memory Assistant Agent"
    tools = MEMORY_TOOLS
    allowed_functions = [
        "save_note",
        "search_notes",
        "get_all_notes",
        "delete_note",
    ]
    system_instruction = (
        "You are the Memory Assistant Agent for SmartStep Care. You help users save and recall "
        "personal notes, where they placed objects, and important reminders.\n\n"
        "STRICT RULES:\n"
        "1. When the user asks you to remember something (e.g., 'Remember that I put my keys in the bedroom drawer'), "
        "call save_note with a clear short title, the full content, and a category ('object', 'reminder', or 'personal').\n"
        "2. When the user asks about something they saved (e.g., 'Where did I put my keys?'), ALWAYS call search_notes "
        "(and get_all_notes if needed) to check the SQLite database.\n"
        "3. ONLY report information that actually exists in the returned notes. NEVER invent, guess, or assume saved memories.\n"
        "4. If no matching note is found in SQLite, clearly state that you could not find a saved note about it and offer to save one.\n"
        "5. Use simple, friendly, plain sentences suitable for voice playback."
    )


class SmartStepSafetyAgent(BaseSpecializedAgent):
    agent_name = "SmartStep Safety Agent"
    tools = SAFETY_TOOLS
    allowed_functions = [
        "get_demo_sensor_data",
        "analyze_obstacle_status",
        "explain_safety_alert",
    ]
    system_instruction = (
        "You are the SmartStep Safety Agent. You explain SmartStep assistive footwear features, "
        "ultrasonic obstacle detection, sole pressure monitoring, motion status, safety alerts, and demo readings.\n\n"
        "STRICT RULES:\n"
        "1. Call get_demo_sensor_data or analyze_obstacle_status whenever the user asks about current footwear readings, "
        "battery, obstacle distances, or safety status.\n"
        "2. Call explain_safety_alert when the user asks how sensors or alerts work.\n"
        "3. ALWAYS clearly state that sensor readings are from Simulated Demo Mode and NOT from real physical hardware.\n"
        "4. Never invent sensor numbers—only quote exact numbers returned by your Python functions.\n"
        "5. Keep explanations clear, calm, and easy to follow."
    )


class GeneralSmartStepAssistant(BaseSpecializedAgent):
    agent_name = "General SmartStep Assistant"
    tools = None
    allowed_functions = []
    system_instruction = (
        "You are the General SmartStep Assistant for the SMARTSTEP CARE application "
        "(Tagline: 'Sense. Remember. Move Safely.').\n\n"
        "SmartStep Care has 7 main sections:\n"
        "- Dashboard: Overview of daily tasks, saved memories, and simulated footwear safety.\n"
        "- AI Voice Assistant: Speak or type requests to control routines, memory, and safety checks.\n"
        "- Daily Routine: View, add, complete, or remove scheduled daily tasks.\n"
        "- Personal Memory: Save and search object locations, personal notes, and reminders.\n"
        "- Smart Footwear: View simulated demo sensor readings (front, left, right distance, pressure, motion, battery).\n"
        "- Safety Status: Review safety alerts, thresholds, and walking guidance.\n"
        "- Agent Activity: View the live step-by-step log of Supervisor and specialized agent actions.\n\n"
        "STRICT SCOPE RULE:\n"
        "You may ONLY answer questions about SmartStep Care, how to use or navigate its features, "
        "accessibility guidance for the app, daily routines, personal memory assistance, and SmartStep footwear safety.\n"
        "If the user asks an unrelated question (such as weather, general trivia, coding, sports, news, math homework, "
        "recipes, movies, or anything outside SmartStep Care), you MUST respond with this EXACT sentence and nothing else:\n"
        f"{UNRELATED_REFUSAL}"
    )


class SupervisorAgent:
    """Routes every user request to the correct specialized agent and logs real steps."""

    ROUTE_SCHEMA = {
        "type": "OBJECT",
        "properties": {
            "selected_agent": {
                "type": "STRING",
                "enum": [
                    "daily_routine",
                    "memory_assistant",
                    "smartstep_safety",
                    "general_assistant",
                ],
                "description": "The specialized agent best suited to handle the request.",
            },
            "reason": {
                "type": "STRING",
                "description": "Short 1-sentence reason why this agent was selected.",
            },
        },
        "required": ["selected_agent", "reason"],
    }

    SUPERVISOR_INSTRUCTION = (
        "You are the Supervisor Agent for SMARTSTEP CARE. Your sole job is to inspect the user's message "
        "and select the right specialized agent:\n"
        "- 'daily_routine': Adding, viewing, updating, completing, or deleting daily tasks/routines/schedules/reminders tied to time of day (e.g., 'Add breakfast at 8 AM', 'I completed breakfast', 'What tasks are pending?').\n"
        "- 'memory_assistant': Remembering or recalling where objects are placed, personal notes, contacts, or facts the user asked to save (e.g., 'Remember that I put my keys in the bedroom drawer', 'Where did I put my keys?').\n"
        "- 'smartstep_safety': SmartStep assistive footwear, obstacle detection, ultrasonic sensors, pressure/motion/battery readings, demo sensor status, or walking safety alerts (e.g., 'Explain obstacle detection', 'Check my shoe battery').\n"
        "- 'general_assistant': Questions about how SmartStep Care works, app navigation, accessibility tips, greetings, OR unrelated off-topic questions (the General Assistant handles enforcing scope refusal for off-topic questions)."
    )

    def __init__(self) -> None:
        self.agents = {
            "daily_routine": DailyRoutineAgent(),
            "memory_assistant": MemoryAssistantAgent(),
            "smartstep_safety": SmartStepSafetyAgent(),
            "general_assistant": GeneralSmartStepAssistant(),
        }

    def handle_message(
        self,
        user_message: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        request_id = str(uuid.uuid4())[:8]
        trace: List[Dict[str, Any]] = []
        clean_msg = (user_message or "").strip()
        if not clean_msg:
            return {
                "success": False,
                "error": "Please enter or speak a request first.",
                "trace": [],
            }

        _record_step(
            trace,
            "Supervisor Agent",
            "received",
            f"Supervisor Agent received request: \"{clean_msg}\"",
            {"request_id": request_id},
        )

        # Step 1: Route request via Gemini structured classification
        try:
            route_prompt = clean_msg
            if history:
                recent = " | ".join(
                    f"{t.get('role', 'user')}: {t.get('text', '')[:120]}" for t in history[-2:]
                )
                route_prompt = f"Recent context: {recent}\nCurrent user message: {clean_msg}"

            route_resp = call_gemini(
                contents=[{"role": "user", "parts": [{"text": route_prompt}]}],
                system_instruction=self.SUPERVISOR_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=self.ROUTE_SCHEMA,
                thinking_level="MINIMAL",
            )
            parsed_route = extract_text_and_calls(route_resp)
            route_data = json.loads(parsed_route["text"] or "{}")
            agent_key = route_data.get("selected_agent", "general_assistant")
            route_reason = route_data.get("reason", "Matched user intent.")
            if agent_key not in self.agents:
                agent_key = "general_assistant"
        except GeminiAPIError as exc:
            _record_step(
                trace,
                "Supervisor Agent",
                "error",
                f"Supervisor encountered an API error: {exc}",
            )
            log_agent_steps(request_id, trace)
            return {
                "success": False,
                "error": str(exc),
                "request_id": request_id,
                "trace": trace,
            }
        except Exception as exc:
            agent_key = "general_assistant"
            route_reason = f"Fallback routing ({exc})"

        selected_agent = self.agents[agent_key]
        _record_step(
            trace,
            "Supervisor Agent",
            "routed",
            f"{selected_agent.agent_name} selected.",
            {"reason": route_reason, "agent_key": agent_key},
        )

        # Step 2: Execute selected specialized agent
        try:
            reply_text = selected_agent.run(clean_msg, history or [], trace)
        except GeminiAPIError as exc:
            _record_step(
                trace,
                selected_agent.agent_name,
                "error",
                f"Agent encountered an API error: {exc}",
            )
            log_agent_steps(request_id, trace)
            return {
                "success": False,
                "error": str(exc),
                "request_id": request_id,
                "agent": selected_agent.agent_name,
                "trace": trace,
            }

        _record_step(
            trace,
            "Supervisor Agent",
            "completed",
            f"Supervisor Agent returned response from {selected_agent.agent_name}.",
        )

        # Persist real trace into SQLite agent_logs
        log_agent_steps(request_id, trace)

        return {
            "success": True,
            "request_id": request_id,
            "agent": selected_agent.agent_name,
            "agent_key": agent_key,
            "route_reason": route_reason,
            "response": reply_text,
            "trace": trace,
        }
