from __future__ import annotations

import asyncio
import json
import subprocess
import urllib.error
import urllib.request
from typing import Any

from backend.core.vault import delete_secret, get_secret, mask_secret, set_secret

GITHUB_TOKEN_KEY = "github_token"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class AccountError(RuntimeError):
    """Erro controlado de autenticação ou validação de conta GitHub."""


def _fetch_github_user_sync(token: str) -> dict[str, Any]:
    req = urllib.request.Request(
        "https://api.github.com/user",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "GitWatch-Desktop/0.2",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise AccountError("Token GitHub inválido ou expirado.") from exc
        raise AccountError(f"GitHub respondeu HTTP {exc.code}.") from exc
    except Exception as exc:
        raise AccountError(f"Não foi possível conectar ao GitHub: {exc}") from exc

    return {
        "login": data.get("login"),
        "name": data.get("name") or data.get("login"),
        "email": data.get("email"),
        "avatar_url": data.get("avatar_url"),
    }


def _read_global_git_identity() -> dict[str, str | None]:
    def _cfg(key: str) -> str | None:
        try:
            proc = subprocess.run(
                ["git", "config", "--global", "--get", key],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        except Exception:
            pass
        return None

    return {"name": _cfg("user.name"), "email": _cfg("user.email")}


async def login_with_token(raw_token: str) -> dict[str, Any]:
    token = raw_token.strip()
    if len(token) < 20 or any(ch.isspace() for ch in token):
        raise AccountError("Formato de token GitHub inválido.")

    user = await asyncio.to_thread(_fetch_github_user_sync, token)
    if not set_secret(GITHUB_TOKEN_KEY, token, username=user["login"] or "github"):
        raise AccountError("Falha ao salvar o token no Gerenciador de Credenciais do Windows.")

    return {
        "mode": "token",
        "login": user["login"],
        "name": user["name"],
        "email": user["email"],
        "avatar_url": user["avatar_url"],
    }


def logout_github(clear_gcm: bool = False) -> dict[str, Any]:
    delete_secret(GITHUB_TOKEN_KEY)
    gcm_cleared = False
    if clear_gcm:
        try:
            proc = subprocess.run(
                ["git", "credential", "reject"],
                input="protocol=https\nhost=github.com\n\n",
                text=True,
                capture_output=True,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
            )
            gcm_cleared = proc.returncode == 0
        except Exception:
            gcm_cleared = False
    return {
        "account": {
            "mode": "system",
            "login": None,
            "name": None,
            "email": None,
            "avatar_url": None,
        },
        "gcm_cleared": gcm_cleared,
    }


def get_active_github_token() -> str | None:
    return get_secret(GITHUB_TOKEN_KEY)


def get_account_public_status(config: dict[str, Any]) -> dict[str, Any]:
    """Retorna apenas metadados seguros da conta (nunca expõe o token real)."""
    stored = get_secret(GITHUB_TOKEN_KEY)
    meta = config.get("github_account", {}) if isinstance(config, dict) else {}
    identity = _read_global_git_identity()
    if stored and meta.get("mode") == "token":
        return {
            "mode": "token",
            "connected": True,
            "login": meta.get("login"),
            "name": meta.get("name"),
            "email": meta.get("email") or identity.get("email"),
            "avatar_url": meta.get("avatar_url"),
            "token_masked": mask_secret(stored),
            "system_git_name": identity.get("name"),
            "system_git_email": identity.get("email"),
        }
    return {
        "mode": "system",
        "connected": False,
        "login": None,
        "name": identity.get("name"),
        "email": identity.get("email"),
        "avatar_url": None,
        "token_masked": None,
        "system_git_name": identity.get("name"),
        "system_git_email": identity.get("email"),
    }
