from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Callable

from backend.core.config import APP_NAME, ASSETS_DIR
from backend.core.security import sanitize_log_text

VALID_SOUNDS = {"default", "silent", "im", "mail", "reminder", "sms"}
VALID_DURATIONS = {"short", "long"}
_SAFE_TAG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _escape_ps_cdata(text: str) -> str:
    """
    Neutraliza sequências que poderiam quebrar o bloco CDATA do XML ou a string
    here-string (@\"...\"@) montada internamente pelo winotify no PowerShell.
    """
    escaped = text.replace("]]>", "] ]>")
    escaped = escaped.replace("`", "``").replace("$", "`$").replace('"', "'")
    return escaped


def _sanitize_tag(raw_tag: str | None) -> str:
    if not raw_tag:
        return "gitwatch-notice"
    cleaned = _SAFE_TAG_RE.sub("-", str(raw_tag)).strip("-")
    return (cleaned[:40] or "gitwatch-notice")


def send_windows_toast(
    title: str,
    message: str,
    on_click: Callable[[], None] | None = None,
    sound: str = "default",
    duration: str = "short",
    show_icon: bool = True,
    icon_path: str | None = None,
    tag: str | None = None,
) -> None:
    """
    Dispara notificação Toast nativa do Windows sem bloquear a UI.
    Todos os textos são sanitizados contra XML/PowerShell Injection antes do envio.
    """
    safe_title = _escape_ps_cdata(sanitize_log_text(title, 80))
    safe_message = _escape_ps_cdata(sanitize_log_text(message, 220))
    safe_sound = sound if sound in VALID_SOUNDS else "default"
    safe_duration = duration if duration in VALID_DURATIONS else "short"
    safe_tag = _sanitize_tag(tag)

    resolved_icon = ""
    if show_icon:
        candidate = Path(icon_path) if icon_path else (ASSETS_DIR / "gitwatch_toast.png")
        if candidate.is_file():
            resolved_icon = str(candidate.resolve()).replace("`", "``").replace("$", "`$")

    def _emit() -> None:
        try:
            from winotify import Notification, audio

            sound_map = {
                "default": audio.Default,
                "im": audio.IM,
                "mail": audio.Mail,
                "reminder": audio.Reminder,
                "sms": audio.SMS,
            }

            toast = Notification(
                app_id=APP_NAME,
                title=safe_title,
                msg=safe_message,
                icon=resolved_icon,
                duration=safe_duration,
            )
            toast.tag = safe_tag
            # Só chama set_audio quando não for silencioso; caso contrário o winotify emite <audio silent="true" />
            if safe_sound != "silent":
                toast.set_audio(sound_map.get(safe_sound, audio.Default), loop=False)
            toast.show()
        except Exception:
            # Fallback silencioso se o subsistema de notificações estiver desabilitado no Windows
            pass

    threading.Thread(target=_emit, daemon=True, name="gitwatch-toast").start()
