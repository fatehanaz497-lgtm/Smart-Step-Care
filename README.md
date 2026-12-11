# SMARTSTEP CARE

**Sense. Remember. Move Safely.**

SMARTSTEP CARE is a beginner-friendly Python multi-agent AI assistive application designed for visually impaired users, people with memory difficulties, and anyone who needs gentle support managing daily routines.

## Project Architecture

The application uses a simple, modular Python backend with one Supervisor Agent and four specialized agents:

1. **Supervisor Agent (`agents.py`)**: Receives every user request, decides which specialized agent should handle it, and returns the final response.
2. **Daily Routine Agent (`agents.py` + `tools.py`)**: Creates, views, searches, updates, completes, and deletes daily tasks stored in SQLite.
3. **Memory Assistant Agent (`agents.py` + `tools.py`)**: Saves and retrieves personal notes, object locations, and reminders from SQLite without RAG or vector databases.
4. **SmartStep Safety Agent (`agents.py` + `tools.py`)**: Explains SmartStep footwear sensors, safety alerts, and reads simulated demo sensor values.
5. **General SmartStep Assistant (`agents.py`)**: Answers questions about SMARTSTEP CARE features and accessibility, while politely declining unrelated topics.

## Project Files

- `app.py`: Python HTTP server and REST API running on port `3000`.
- `agents.py`: Supervisor Agent and the four specialized AI agents with Gemini function calling.
- `tools.py`: Real Python functions (`add_task`, `get_tasks`, `search_task`, `complete_task`, `update_task`, `delete_task`, `save_note`, `search_notes`, `get_all_notes`, `delete_note`, `get_demo_sensor_data`, `analyze_obstacle_status`, `explain_safety_alert`).
- `database.py`: SQLite database setup and logging (`tasks`, `personal_notes`, `task_history`, `agent_logs`).
- `gemini_client.py`: Lightweight Python Gemini REST API client using `urllib.request`.
- `index.html`, `static/styles.css`, `static/app.js`: Accessible web interface with browser voice recognition and speech synthesis.
- `requirements.txt`: Python dependency notes (uses Python standard library only).

## Setup and Run Instructions

### 1. Check Python Version

Make sure Python 3.10 or newer is installed:

```bash
python3 --version
```

### 2. Set Your Gemini API Key

Set `GEMINI_API_KEY` in your environment (or create a `.env` file in the project folder):

```bash
export GEMINI_API_KEY="your_gemini_api_key_here"
```

### 3. Start SMARTSTEP CARE

Run the Python application directly:

```bash
python3 app.py
```

Open your browser and visit `http://localhost:3000`.

## Example Prompts to Try

- **Daily Routine**: `"Add breakfast at 8 AM."` or `"I completed breakfast."`
- **Personal Memory**: `"Remember that I put my keys in the bedroom drawer."` followed by `"Where did I put my keys?"`
- **SmartStep Safety**: `"Explain obstacle detection."` or `"Analyze my current footwear status."`
- **General Help**: `"How does SmartStep Care work?"`
- **Out-of-Scope Check**: `"What is the weather in Tokyo?"`

## Simulated Demo Mode Notice

The Smart Footwear and Safety Status views use clearly labeled simulated sensor data (`Normal Walking`, `Front Obstacle`, `Left Obstacle`, `Right Obstacle`, and `Low Battery`). No physical ESP32 hardware is required.
