from __future__ import annotations

import threading
from collections import deque
from datetime import datetime
from typing import Any

from backend.core.config import LOGS_DIR, ensure_directories
from backend.core.security import sanitize_log_text

_lock = threading.Lock()
_recent_entries: deque[dict[str, Any]] = deque(maxlen=250)


def log_event(level: str, action: str, message: str, repo_name: str | None = None) -> dict[str, Any]:
    """Registra evento de auditoria em arquivo físico /logs/ e em memória para streaming."""
    ensure_directories()
    now = datetime.now()
    entry: dict[str, Any] = {
        "timestamp": now.isoformat(timespec="seconds"),
        "time_short": now.strftime("%H:%M:%S"),
        "level": sanitize_log_text(level.upper(), 16),
        "action": sanitize_log_text(action, 40),
        "repo": sanitize_log_text(repo_name, 80) if repo_name else None,
        "message": sanitize_log_text(message, 400),
    }

    log_file = LOGS_DIR / f"gitwatch_{now.strftime('%Y-%m-%d')}.log"
    repo_part = f" [{entry['repo']}]" if entry["repo"] else ""
    line = f"[{entry['timestamp']}] [{entry['level']}] [{entry['action']}]{repo_part} {entry['message']}\n"

    with _lock:
        _recent_entries.appendleft(entry)
        try:
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(line)
        except OSError:
            pass

    return entry


def get_recent_logs(limit: int = 80) -> list[dict[str, Any]]:
    with _lock:
        return list(_recent_entries)[: max(1, min(limit, 250))]
