"""Durable, append-only transcript of speech handled by the application."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import config


def append(user_id, source, text, request_id=None):
    if source not in {"user", "assistant", "ambient", "proactive"}:
        raise ValueError("Invalid conversation source")
    content = " ".join(text.split())[:8000]
    if not content:
        return
    path = Path(config.CONVERSATION_LOG_DB_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path, timeout=5) as db:
        db.execute("CREATE TABLE IF NOT EXISTS conversation_events (id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, source TEXT NOT NULL, content TEXT NOT NULL, request_id TEXT, created_at TEXT NOT NULL)")
        db.execute("CREATE INDEX IF NOT EXISTS conversation_events_user ON conversation_events(user_id,id)")
        db.execute("INSERT INTO conversation_events(user_id,source,content,request_id,created_at) VALUES (?,?,?,?,?)",
                   (user_id or "anonymous", source, content, request_id, datetime.now(timezone.utc).isoformat()))


def recent(user_id, limit=8):
    path = Path(config.CONVERSATION_LOG_DB_FILE)
    if not path.exists():
        return []
    with sqlite3.connect(path, timeout=5) as db:
        rows = db.execute("SELECT source,content FROM conversation_events WHERE user_id=? ORDER BY id DESC LIMIT ?",
                          (user_id or "anonymous", limit)).fetchall()
    return list(reversed(rows))
