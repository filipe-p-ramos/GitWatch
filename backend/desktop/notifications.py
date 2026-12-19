from __future__ import annotations

import threading
from typing import Callable

from backend.core.config import APP_NAME
from backend.core.security import sanitize_log_text


def send_windows_toast(
    title: str,
    message: str,
    on_click: Callable[[], None] | None = None,
) -> None:
    """
    Dispara notificação Toast nativa do Windows sem bloquear a UI.
    Todos os textos são sanitizados antes do envio.
    """
    safe_title = sanitize_log_text(title, 80)
    safe_message = sanitize_log_text(message, 220)

    def _emit() -> None:
        try:
            from winotify import Notification, audio

            toast = Notification(
                app_id=APP_NAME,
                title=safe_title,
                msg=safe_message,
                duration="short",
            )
            toast.set_audio(audio.Default, loop=False)
            toast.show()
        except Exception:
            # Fallback silencioso se o subsistema de notificações estiver desabilitado no Windows
            pass

    threading.Thread(target=_emit, daemon=True, name="gitwatch-toast").start()
