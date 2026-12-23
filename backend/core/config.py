from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

# Raiz do projeto portable (detectada dinamicamente)
BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
DATA_DIR: Path = BASE_DIR / "data"
LOGS_DIR: Path = BASE_DIR / "logs"
ASSETS_DIR: Path = BASE_DIR / "assets"
FRONTEND_DIST_DIR: Path = BASE_DIR / "frontend" / "dist"
CONFIG_PATH: Path = DATA_DIR / "config.json"
APP_VERSION: str = "0.2.0"
APP_NAME: str = "GitWatch"

_config_lock = threading.Lock()

DEFAULT_CONFIG: dict[str, Any] = {
    "watched_folders": [],
    "ignored_repos": [],
    "poll_interval_seconds": 45,
    "notifications_enabled": True,
    "notify_on_remote_commits": True,
    "notify_on_local_changes": False,
    "notify_on_errors": False,
    "notify_on_sync_actions": False,
    "notification_sound": "default",  # default | silent | im | mail | reminder | sms
    "notification_duration": "short",  # short | long
    "notification_show_icon": True,
    "notification_group_summary": False,
    "notification_max_per_cycle": 3,
    "notification_cooldown_seconds": 60,
    "in_app_toasts_enabled": True,
    "auto_fetch_enabled": True,
    "monitoring_paused": False,
    "scan_depth": 2,
    "window_mode": "panel",
    "panel_bounds": {"x": None, "y": None, "width": 465, "height": 820},
    "taskbar_bounds": {"x": None, "y": None, "width": 420, "height": 38},
    "dock_position": "overlay",  # "overlay" (em cima da barra) ou "above" (acima da barra)
    "taskbar_locked": False,
    # Configurações de geração de commit por IA (a API Key fica apenas em RAM durante a sessão!)
    "ai": {
        "provider": "gemini",  # gemini | groq | openai | ollama
        "model": "gemini-3.5-flash-lite",
        "language": "pt-BR",  # pt-BR | en
        "ollama_url": "http://127.0.0.1:11434",
    },
}


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)


def normalize_folder_path(raw_path: str) -> Path:
    """Normaliza e valida um caminho de diretório sem aceitar path relativo perigoso."""
    if not raw_path or not raw_path.strip():
        raise ValueError("Caminho de pasta inválido ou vazio.")
    cleaned = os.path.expandvars(raw_path.strip().strip('"'))
    candidate = Path(cleaned).expanduser().resolve()
    if not candidate.exists():
        raise ValueError(f"A pasta não existe: {candidate}")
    if not candidate.is_dir():
        raise ValueError(f"O caminho informado não é uma pasta: {candidate}")
    return candidate


def load_config() -> dict[str, Any]:
    ensure_directories()
    with _config_lock:
        if not CONFIG_PATH.exists():
            cfg = json.loads(json.dumps(DEFAULT_CONFIG))
            _save_config_unlocked(cfg)
            return cfg
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("Configuração inválida")
        except Exception:
            cfg = json.loads(json.dumps(DEFAULT_CONFIG))
            _save_config_unlocked(cfg)
            return cfg

        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        had_legacy_account = "github_account" in raw
        for key, value in raw.items():
            if key in merged:
                if isinstance(merged[key], dict) and isinstance(value, dict):
                    merged[key].update(value)
                else:
                    merged[key] = value
        if had_legacy_account:
            _save_config_unlocked(merged)
        return merged


def _save_config_unlocked(cfg: dict[str, Any]) -> None:
    """Gravação atômica via arquivo temporário para evitar corrupção em caso de queda."""
    tmp_path = CONFIG_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp_path, CONFIG_PATH)


def save_config(cfg: dict[str, Any]) -> dict[str, Any]:
    ensure_directories()
    with _config_lock:
        _save_config_unlocked(cfg)
        return json.loads(json.dumps(cfg))
