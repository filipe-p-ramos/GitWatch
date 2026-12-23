from __future__ import annotations

import asyncio
import json
import re
import subprocess
import threading
import urllib.error
import urllib.parse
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


_GH_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_ALLOWED_MERGE_METHODS = {"merge", "squash", "rebase"}


def _validate_gh_repo_slug(owner: str, repo: str) -> tuple[str, str]:
    clean_owner = (owner or "").strip()
    clean_repo = (repo or "").strip()
    if (
        not clean_owner
        or not clean_repo
        or clean_owner in {".", ".."}
        or clean_repo in {".", ".."}
        or not _GH_SLUG_RE.match(clean_owner)
        or not _GH_SLUG_RE.match(clean_repo)
    ):
        raise AccountError("Identificador de repositório GitHub inválido.")
    return urllib.parse.quote(clean_owner, safe=""), urllib.parse.quote(clean_repo, safe="")


def _validate_pr_number(pr_number: int) -> int:
    try:
        num = int(pr_number)
    except (TypeError, ValueError) as exc:
        raise AccountError("Número de Pull Request inválido.") from exc
    if num < 1 or num > 10_000_000:
        raise AccountError("Número de Pull Request fora do intervalo permitido.")
    return num


def _github_api_request_sync(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 20.0,
) -> Any:
    """
    Executa chamada autenticada à API REST do GitHub (HTTPS fixo em api.github.com).
    Previne SSRF ao aceitar apenas caminhos relativos iniciados por '/'.
    """
    token = get_secret(GITHUB_TOKEN_KEY)
    if not token:
        raise AccountError("Sessão GitHub não autenticada. Faça login primeiro.")
    if not path.startswith("/"):
        raise AccountError("Caminho de API inválido.")

    url = f"https://api.github.com{path}"
    data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "GitWatch-Desktop/0.2",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if data_bytes is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")
            if err_body.strip():
                parsed_err = json.loads(err_body)
                if isinstance(parsed_err, dict):
                    detail = str(parsed_err.get("message") or "").strip()
        except Exception:
            detail = ""
        if exc.code == 401:
            raise AccountError("Token GitHub inválido ou expirado.") from exc
        if exc.code == 403:
            raise AccountError(detail or "Permissão insuficiente ou limite da API do GitHub atingido.") from exc
        if exc.code == 404:
            raise AccountError(detail or "Repositório ou Pull Request não encontrado no GitHub.") from exc
        if exc.code in {405, 409, 422}:
            raise AccountError(detail or f"Operação não permitida pelo GitHub (HTTP {exc.code}).") from exc
        raise AccountError(detail or f"GitHub respondeu HTTP {exc.code}.") from exc
    except Exception as exc:
        raise AccountError(f"Não foi possível conectar ao GitHub: {exc}") from exc


def _normalize_pr_item(item: dict[str, Any], include_details: bool = False) -> dict[str, Any]:
    user = item.get("user") if isinstance(item.get("user"), dict) else {}
    head = item.get("head") if isinstance(item.get("head"), dict) else {}
    base = item.get("base") if isinstance(item.get("base"), dict) else {}
    labels_raw = item.get("labels") if isinstance(item.get("labels"), list) else []
    labels = [
        {"name": str(lb.get("name") or ""), "color": str(lb.get("color") or "3794ff")}
        for lb in labels_raw[:6]
        if isinstance(lb, dict) and lb.get("name")
    ]
    body_text = str(item.get("body") or "")
    normalized: dict[str, Any] = {
        "number": int(item.get("number") or 0),
        "title": str(item.get("title") or "").strip(),
        "state": str(item.get("state") or "open"),
        "draft": bool(item.get("draft", False)),
        "user_login": str(user.get("login") or "desconhecido"),
        "user_avatar": str(user.get("avatar_url") or ""),
        "head_ref": str(head.get("ref") or ""),
        "head_sha": str(head.get("sha") or ""),
        "base_ref": str(base.get("ref") or "main"),
        "html_url": str(item.get("html_url") or ""),
        "created_at": str(item.get("created_at") or ""),
        "updated_at": str(item.get("updated_at") or ""),
        "labels": labels,
        "body": body_text[:4000],
    }
    if include_details:
        normalized.update(
            {
                "mergeable": item.get("mergeable"),
                "mergeable_state": str(item.get("mergeable_state") or "unknown"),
                "additions": int(item.get("additions") or 0),
                "deletions": int(item.get("deletions") or 0),
                "changed_files": int(item.get("changed_files") or 0),
                "commits": int(item.get("commits") or 0),
                "comments": int(item.get("comments") or 0),
            }
        )
    return normalized


def _fetch_checks_summary_sync(owner_q: str, repo_q: str, sha: str) -> dict[str, int | str] | None:
    if not sha or not re.match(r"^[0-9a-fA-F]{7,40}$", sha):
        return None
    try:
        data = _github_api_request_sync("GET", f"/repos/{owner_q}/{repo_q}/commits/{sha}/check-runs?per_page=20", timeout=10.0)
        runs = data.get("check_runs") if isinstance(data, dict) else []
        if not isinstance(runs, list) or not runs:
            return None
        total = len(runs)
        passed = sum(1 for r in runs if isinstance(r, dict) and r.get("conclusion") in {"success", "neutral", "skipped"})
        failed = sum(1 for r in runs if isinstance(r, dict) and r.get("conclusion") in {"failure", "cancelled", "timed_out", "action_required"})
        pending = sum(1 for r in runs if isinstance(r, dict) and r.get("status") != "completed")
        state = "failure" if failed > 0 else "pending" if pending > 0 else "success"
        return {"total": total, "passed": passed, "failed": failed, "pending": pending, "state": state}
    except Exception:
        return None


def list_repo_pull_requests_sync(owner: str, repo: str, state: str = "open", per_page: int = 30) -> list[dict[str, Any]]:
    """Lista Pull Requests de um repositório no GitHub."""
    owner_q, repo_q = _validate_gh_repo_slug(owner, repo)
    safe_state = state if state in {"open", "closed", "all"} else "open"
    safe_per_page = max(1, min(int(per_page), 50))
    raw_items = _github_api_request_sync(
        "GET",
        f"/repos/{owner_q}/{repo_q}/pulls?state={safe_state}&sort=updated&direction=desc&per_page={safe_per_page}",
    )
    if not isinstance(raw_items, list):
        return []
    return [_normalize_pr_item(item, include_details=False) for item in raw_items if isinstance(item, dict) and item.get("number")]


def get_repo_pull_request_sync(owner: str, repo: str, pr_number: int) -> dict[str, Any]:
    """Obtém detalhes completos e status de merge de um Pull Request específico."""
    owner_q, repo_q = _validate_gh_repo_slug(owner, repo)
    num = _validate_pr_number(pr_number)
    item = _github_api_request_sync("GET", f"/repos/{owner_q}/{repo_q}/pulls/{num}")
    if not isinstance(item, dict):
        raise AccountError("Resposta inesperada ao buscar detalhes do Pull Request.")
    normalized = _normalize_pr_item(item, include_details=True)
    checks = _fetch_checks_summary_sync(owner_q, repo_q, normalized.get("head_sha", ""))
    normalized["checks"] = checks
    return normalized


def merge_repo_pull_request_sync(
    owner: str,
    repo: str,
    pr_number: int,
    merge_method: str = "merge",
    commit_title: str | None = None,
) -> dict[str, Any]:
    """Executa o merge de um Pull Request diretamente pela API do GitHub."""
    owner_q, repo_q = _validate_gh_repo_slug(owner, repo)
    num = _validate_pr_number(pr_number)
    method = (merge_method or "merge").strip().lower()
    if method not in _ALLOWED_MERGE_METHODS:
        raise AccountError("Método de merge inválido. Use: merge, squash ou rebase.")
    payload: dict[str, Any] = {"merge_method": method}
    if commit_title and commit_title.strip():
        payload["commit_title"] = commit_title.strip()[:200]
    res = _github_api_request_sync("PUT", f"/repos/{owner_q}/{repo_q}/pulls/{num}/merge", payload=payload, timeout=30.0)
    if not isinstance(res, dict):
        return {"merged": True, "message": "Pull Request mesclado."}
    return {
        "merged": bool(res.get("merged", True)),
        "sha": str(res.get("sha") or ""),
        "message": str(res.get("message") or "Pull Request mesclado com sucesso."),
    }


def update_repo_pull_request_branch_sync(owner: str, repo: str, pr_number: int) -> dict[str, Any]:
    """Atualiza a branch do PR no GitHub trazendo os commits novos da branch base."""
    owner_q, repo_q = _validate_gh_repo_slug(owner, repo)
    num = _validate_pr_number(pr_number)
    res = _github_api_request_sync("PUT", f"/repos/{owner_q}/{repo_q}/pulls/{num}/update-branch", payload={}, timeout=30.0)
    return {"message": str((res or {}).get("message") or "Branch do PR atualizada com a base.")}


def close_repo_pull_request_sync(owner: str, repo: str, pr_number: int) -> dict[str, Any]:
    """Fecha um Pull Request aberto sem realizar merge."""
    owner_q, repo_q = _validate_gh_repo_slug(owner, repo)
    num = _validate_pr_number(pr_number)
    res = _github_api_request_sync("PATCH", f"/repos/{owner_q}/{repo_q}/pulls/{num}", payload={"state": "closed"}, timeout=20.0)
    return _normalize_pr_item(res if isinstance(res, dict) else {"number": num, "state": "closed"}, include_details=False)
