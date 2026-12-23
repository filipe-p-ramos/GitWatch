from __future__ import annotations

import asyncio
import json
import subprocess
import threading
import urllib.error
import urllib.request
from typing import Any

from backend.core.vault import (
    clear_all_secrets,
    delete_env_secret,
    delete_secret,
    get_env_secret,
    get_secret,
    mask_secret,
    set_env_secret,
    set_secret,
)

GITHUB_TOKEN_KEY = "github_token"
GITHUB_ENV_KEY = "GITWATCH_GITHUB_TOKEN"
GITHUB_ENV_LOGIN = "GITWATCH_GITHUB_LOGIN"
GITHUB_ENV_NAME = "GITWATCH_GITHUB_NAME"
GITHUB_ENV_AVATAR = "GITWATCH_GITHUB_AVATAR"
GITHUB_ENV_FALLBACKS = ("GITHUB_TOKEN",)
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_account_lock = threading.Lock()
_active_account: dict[str, Any] | None = None
_profile_warmed = False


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


def list_github_repos_sync(query: str | None = None, per_page: int = 100) -> list[dict[str, Any]]:
    """Lista repositórios acessíveis pela conta GitHub autenticada (públicos e privados)."""
    token = get_secret(GITHUB_TOKEN_KEY)
    if not token:
        raise AccountError("Sessão GitHub não autenticada. Faça login primeiro.")

    safe_per_page = max(1, min(int(per_page), 100))
    url = (
        f"https://api.github.com/user/repos"
        f"?affiliation=owner,collaborator,organization_member"
        f"&sort=updated&direction=desc&per_page={safe_per_page}"
    )
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "GitWatch-Desktop/0.2",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_items = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise AccountError("Token GitHub inválido ou expirado.") from exc
        if exc.code == 403:
            raise AccountError("Acesso negado ou limite da API do GitHub atingido.") from exc
        raise AccountError(f"GitHub respondeu HTTP {exc.code}.") from exc
    except Exception as exc:
        raise AccountError(f"Não foi possível listar repositórios do GitHub: {exc}") from exc

    if not isinstance(raw_items, list):
        raise AccountError("Resposta inesperada da API do GitHub.")

    needle = (query or "").strip().lower()
    repos: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        full_name = str(item.get("full_name") or "").strip()
        name = str(item.get("name") or "").strip()
        clone_url = str(item.get("clone_url") or "").strip()
        description = str(item.get("description") or "").strip()
        if not full_name or not name or not clone_url:
            continue
        if needle:
            haystack = f"{full_name} {description} {item.get('language') or ''}".lower()
            if needle not in haystack:
                continue
        owner_obj = item.get("owner") if isinstance(item.get("owner"), dict) else {}
        repos.append(
            {
                "id": item.get("id"),
                "name": name,
                "full_name": full_name,
                "owner": str(owner_obj.get("login") or ""),
                "description": description,
                "private": bool(item.get("private", False)),
                "fork": bool(item.get("fork", False)),
                "default_branch": str(item.get("default_branch") or "main"),
                "language": item.get("language"),
                "updated_at": item.get("updated_at"),
                "clone_url": clone_url,
                "html_url": str(item.get("html_url") or ""),
            }
        )
    return repos


def _get_saved_token() -> str | None:
    return get_env_secret(GITHUB_ENV_KEY, GITHUB_ENV_FALLBACKS)


def _save_profile_metadata(user: dict[str, Any]) -> None:
    if user.get("login"):
        set_env_secret(GITHUB_ENV_LOGIN, str(user["login"]))
    if user.get("name"):
        set_env_secret(GITHUB_ENV_NAME, str(user["name"]))
    if user.get("avatar_url"):
        set_env_secret(GITHUB_ENV_AVATAR, str(user["avatar_url"]))


def _read_saved_profile_metadata() -> dict[str, str | None]:
    return {
        "login": get_env_secret(GITHUB_ENV_LOGIN),
        "name": get_env_secret(GITHUB_ENV_NAME),
        "avatar_url": get_env_secret(GITHUB_ENV_AVATAR),
    }


def warm_saved_profile_sync() -> bool:
    """
    Se já houver token salvo no .env sem nome/login/avatar gravados ainda,
    consulta apenas os metadados de exibição (sem iniciar sessão).
    Retorna True se atualizou o perfil.
    """
    global _profile_warmed
    if _profile_warmed:
        return False
    _profile_warmed = True
    saved = _get_saved_token()
    if not saved:
        return False
    meta = _read_saved_profile_metadata()
    if meta.get("login") and meta.get("avatar_url"):
        return False
    try:
        user = _fetch_github_user_sync(saved)
        _save_profile_metadata(user)
        return True
    except Exception:
        return False


def is_authenticated() -> bool:
    """Retorna True somente se houver uma sessão autenticada ativa nesta execução."""
    with _account_lock:
        return bool(_active_account and get_secret(GITHUB_TOKEN_KEY))


def reset_session_account() -> None:
    """
    Garante estado inicial sempre deslogado e limpa resquícios legados do Windows Credential Manager,
    preservando o arquivo local .env (ignorado pelo .gitignore).
    """
    global _active_account
    with _account_lock:
        _active_account = None
    clear_all_secrets()


async def login_with_token(raw_token: str, save_to_env: bool = True) -> dict[str, Any]:
    global _active_account
    token = raw_token.strip()
    if len(token) < 20 or any(ch.isspace() for ch in token):
        raise AccountError("Formato de token GitHub inválido.")

    user = await asyncio.to_thread(_fetch_github_user_sync, token)
    if not set_secret(GITHUB_TOKEN_KEY, token, username=user["login"] or "github"):
        raise AccountError("Falha ao ativar sessão.")

    saved_in_env = False
    if save_to_env:
        saved_in_env = set_env_secret(GITHUB_ENV_KEY, token)
        if not saved_in_env:
            raise AccountError("Falha ao salvar o token no arquivo local .env.")
        _save_profile_metadata(user)
    elif _get_saved_token() == token:
        _save_profile_metadata(user)

    meta = {
        "mode": "env" if saved_in_env or _get_saved_token() == token else "session",
        "login": user["login"],
        "name": user["name"],
        "email": user["email"],
        "avatar_url": user["avatar_url"],
    }
    with _account_lock:
        _active_account = meta
    return dict(meta)


async def login_with_saved_token() -> dict[str, Any]:
    saved = _get_saved_token()
    if not saved:
        raise AccountError("Nenhum token salvo encontrado no arquivo .env.")
    return await login_with_token(saved, save_to_env=False)


def remove_saved_github_token() -> bool:
    removed = delete_env_secret(GITHUB_ENV_KEY)
    for fb in GITHUB_ENV_FALLBACKS:
        removed = delete_env_secret(fb) or removed
    delete_env_secret(GITHUB_ENV_LOGIN)
    delete_env_secret(GITHUB_ENV_NAME)
    delete_env_secret(GITHUB_ENV_AVATAR)
    return removed


def logout_github(clear_gcm: bool = False, remove_saved_token: bool = False) -> dict[str, Any]:
    global _active_account
    with _account_lock:
        _active_account = None
    delete_secret(GITHUB_TOKEN_KEY)
    env_removed = remove_saved_github_token() if remove_saved_token else False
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
        "account": get_account_public_status(),
        "gcm_cleared": gcm_cleared,
        "env_removed": env_removed,
    }


def get_active_github_token() -> str | None:
    return get_secret(GITHUB_TOKEN_KEY)


def get_account_public_status(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Retorna apenas metadados seguros da sessão/token salvo (nunca expõe o token real)."""
    active = get_secret(GITHUB_TOKEN_KEY)
    saved = _get_saved_token()
    saved_meta = _read_saved_profile_metadata() if saved else {}
    with _account_lock:
        meta = dict(_active_account) if _active_account else None

    if active and meta:
        return {
            "mode": "env" if saved and saved == active else "session",
            "connected": True,
            "login": meta.get("login"),
            "name": meta.get("name"),
            "email": meta.get("email"),
            "avatar_url": meta.get("avatar_url"),
            "token_masked": mask_secret(active),
            "has_saved_token": bool(saved),
            "saved_token_masked": mask_secret(saved),
            "saved_login": saved_meta.get("login"),
            "saved_name": saved_meta.get("name"),
            "saved_avatar_url": saved_meta.get("avatar_url"),
        }
    return {
        "mode": "logged_out",
        "connected": False,
        "login": None,
        "name": None,
        "email": None,
        "avatar_url": None,
        "token_masked": None,
        "has_saved_token": bool(saved),
        "saved_token_masked": mask_secret(saved),
        "saved_login": saved_meta.get("login"),
        "saved_name": saved_meta.get("name"),
        "saved_avatar_url": saved_meta.get("avatar_url"),
    }
