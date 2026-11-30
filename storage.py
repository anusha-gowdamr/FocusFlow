import json
import os
import uuid
from datetime import datetime

DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")


def ensure_storage():
    """Create data folder and empty JSON files if they do not exist."""
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, indent=2)
    if not os.path.exists(TASKS_FILE):
        with open(TASKS_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, indent=2)


def _read_json(filepath):
    """Safely load JSON dictionary from disk."""
    ensure_storage()
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_json(filepath, data):
    """Safely write JSON dictionary to disk."""
    ensure_storage()
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# --- USER STORAGE ---

def load_users():
    return _read_json(USERS_FILE)


def save_users(users_dict):
    _write_json(USERS_FILE, users_dict)


# --- USER DATA (TASKS, GOAL, FOCUS LOGS) ---

def get_user_data(username):
    """Return isolated data structure for a single logged-in student."""
    all_data = _read_json(TASKS_FILE)
    if username not in all_data:
        all_data[username] = {
            "daily_goal_hours": 4.0,
            "tasks": [],
            "focus_logs": []  # List of {"date": "YYYY-MM-DD", "minutes": int, "task_id": str}
        }
        _write_json(TASKS_FILE, all_data)
    return all_data[username]


def save_user_data(username, user_data):
    """Save updated tasks, goals, and logs for a specific student."""
    all_data = _read_json(TASKS_FILE)
    all_data[username] = user_data
    _write_json(TASKS_FILE, all_data)


def create_task_dict(
    title,
    subject,
    priority,
    deadline,
    scheduled_date,
    start_time,
    planned_minutes,
    subtasks=None,
):
    """Create a clean, standardized task dictionary."""
    return {
        "id": str(uuid.uuid4())[:8],
        "title": title.strip(),
        "subject": subject.strip() or "General",
        "priority": priority,  # "High", "Medium", "Low"
        "deadline": str(deadline),  # "YYYY-MM-DD"
        "date": str(scheduled_date),  # "YYYY-MM-DD"
        "start_time": start_time,  # "HH:MM" (24-hour)
        "planned_minutes": int(planned_minutes),
        "actual_minutes": 0,
        "status": "Pending",  # "Pending", "In Progress", "Completed"
        "completed_date": None,
        "subtasks": subtasks or [],  # [{"title": str, "done": bool}]
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }