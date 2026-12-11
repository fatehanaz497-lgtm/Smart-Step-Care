"""
SMARTSTEP CARE - Gemini REST API Client
Uses Python standard library (urllib.request) so the app runs cleanly
with zero third-party dependency issues.
"""

import json
import os
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_ENDPOINT = (
    f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
)


class GeminiAPIError(Exception):
    """Raised when the Gemini API returns an error or cannot be reached."""


def call_gemini(
    contents: List[Dict[str, Any]],
    system_instruction: Optional[str] = None,
    tools: Optional[List[Dict[str, Any]]] = None,
    response_mime_type: Optional[str] = None,
    response_schema: Optional[Dict[str, Any]] = None,
    thinking_level: str = "MINIMAL",
) -> Dict[str, Any]:
    """Send a generateContent request to Gemini with retry on transient errors."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiAPIError(
            "GEMINI_API_KEY is not configured in the environment. "
            "Please add your Gemini API key in Settings > Secrets."
        )

    payload: Dict[str, Any] = {
        "contents": contents,
        "generationConfig": {},
    }
    if thinking_level:
        payload["generationConfig"]["thinkingConfig"] = {"thinkingLevel": thinking_level}

    if system_instruction:
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

    if tools:
        payload["tools"] = tools

    if response_mime_type:
        payload["generationConfig"]["responseMimeType"] = response_mime_type

    if response_schema:
        payload["generationConfig"]["responseSchema"] = response_schema

    body = json.dumps(payload).encode("utf-8")
    max_attempts = 3
    last_error: Optional[Exception] = None

    for attempt in range(max_attempts):
        req = urllib.request.Request(
            GEMINI_ENDPOINT,
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
                "User-Agent": "aistudio-build",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt < max_attempts - 1:
                time.sleep(1.5 * (attempt + 1))
                last_error = GeminiAPIError(f"Gemini API HTTP {exc.code}: {err_body}")
                continue
            raise GeminiAPIError(f"Gemini API HTTP {exc.code}: {err_body}") from exc
        except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
            if attempt < max_attempts - 1:
                time.sleep(1.5 * (attempt + 1))
                last_error = GeminiAPIError(f"Network/timeout error contacting Gemini API: {exc}")
                continue
            raise GeminiAPIError(f"Network/timeout error contacting Gemini API: {exc}") from exc

    raise last_error or GeminiAPIError("Gemini API request failed after retries.")


def extract_text_and_calls(api_response: Dict[str, Any]) -> Dict[str, Any]:
    """Extract text parts and functionCall parts from a Gemini response."""
    candidates = api_response.get("candidates", [])
    if not candidates:
        return {"text": "", "function_calls": [], "raw_parts": []}

    content = candidates[0].get("content", {})
    parts = content.get("parts", [])
    texts: List[str] = []
    function_calls: List[Dict[str, Any]] = []

    for part in parts:
        if "text" in part and part["text"]:
            texts.append(part["text"])
        if "functionCall" in part:
            function_calls.append(part["functionCall"])

    return {
        "text": "\n".join(texts).strip(),
        "function_calls": function_calls,
        "raw_parts": parts,
    }
