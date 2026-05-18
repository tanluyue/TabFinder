import json
import os
from datetime import datetime
from typing import List

from .models import BrowserTab
from .detection import is_login_page
from .history import read_all_browser_history

SESSION_FILE = os.path.expanduser("~/.tabfinder_sessions.json")


def load_sessions() -> dict:
    try:
        with open(SESSION_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_sessions(data: dict):
    try:
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def update_sessions(tabs: List[BrowserTab]) -> dict:
    """Record current login state from open tabs AND browser history."""
    sessions = load_sessions()
    now = datetime.now().isoformat()

    for tab in tabs:
        d = tab.domain
        if not d or len(d) < 3:
            continue
        login_page = is_login_page(tab)
        logged_in = not login_page
        key = f"{d}|{tab.browser}"

        if logged_in:
            sessions[key] = {
                "domain": d,
                "browser": tab.browser,
                "title": tab.title,
                "url": tab.url,
                "logged_in": True,
                "last_seen": now,
                "source": "tab",
            }
        elif key not in sessions:
            sessions[key] = {
                "domain": d,
                "browser": tab.browser,
                "title": tab.title,
                "url": tab.url,
                "logged_in": False,
                "last_seen": now,
                "source": "tab",
            }

    history_records = read_all_browser_history()
    for rec in history_records:
        key = f"{rec['domain']}|{rec['browser']}"
        if key in sessions and sessions[key].get("source") == "tab":
            continue
        if key in sessions and sessions[key].get("logged_in") and rec["logged_in"]:
            continue
        if rec["logged_in"]:
            sessions[key] = {
                "domain": rec["domain"],
                "browser": rec["browser"],
                "title": rec["title"],
                "url": rec["url"],
                "logged_in": True,
                "last_seen": rec.get("last_seen", now),
                "source": "history",
            }
        elif key not in sessions:
            sessions[key] = {
                "domain": rec["domain"],
                "browser": rec["browser"],
                "title": rec["title"],
                "url": rec["url"],
                "logged_in": False,
                "last_seen": rec.get("last_seen", now),
                "source": "history",
            }

    _save_sessions(sessions)
    return sessions
