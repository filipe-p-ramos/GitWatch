from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any, Callable

from watchfiles import awatch

from backend.core.audit import get_recent_logs, log_event
from backend.core.config import load_config, normalize_folder_path, save_config
from backend.services.account_service import (
    AccountError,
    close_repo_pull_request_sync,
    get_account_public_status,
    get_repo_pull_request_sync,
    is_authenticated,
    list_github_repos_sync,
    list_repo_pull_requests_sync,
    login_with_saved_token,
    login_with_token,
    logout_github,
    merge_repo_pull_request_sync,
    remove_saved_github_token,
    reset_session_account,
    update_repo_pull_request_branch_sync,
    warm_saved_profile_sync,
)
from backend.services.ai_service import (
    DEFAULT_MODELS,
    generate_commit_message,
    get_ai_public_status,
    is_sensitive_file,
    list_available_models,
    remove_ai_api_key,
    save_ai_api_key,
)
from backend.services.git_service import (
    GitError,
    clone_github_repo,
    commit_repo,
    discover_git_repos,
    fetch_repo,
    get_file_diff,
    get_incoming_commits,
    get_repo_commits,
    get_repo_status,
    make_repo_id,
    parse_github_slug,
    pull_repo,
    push_repo,
    stage_files,
    unstage_files,
    validate_github_clone_url,
)
from backend.services.ws_manager import ConnectionManager

_WATCH_IGNORE_PARTS = {
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "objects",
    "logs",
}


class MonitorService:
    """
    Orquestrador central assíncrono:
    - Mantém registro confiável repo_id -> Path (evita Path Traversal)
    - Executa polling de git fetch no intervalo configurado
    - Monitora alterações locais instantaneamente via watchfiles
    - Garante idempotência nas notificações do Windows (não repete commit já avisado)
    """

    def __init__(self, ws_manager: ConnectionManager) -> None:
        reset_session_account()
        self.ws = ws_manager
        self.config: dict[str, Any] = load_config()
        self._repo_registry: dict[str, tuple[Path, str]] = {}  # repo_id -> (path, root_folder)
        self._repo_states: dict[str, dict[str, Any]] = {}
        self._repo_prs: dict[str, list[dict[str, Any]]] = {}
        self._timeline: list[dict[str, Any]] = []
        self._notified_hashes: set[str] = set()
        self._notified_prs: set[str] = set()
        self._initialized_notifications = False
        self._local_notify_last: dict[str, float] = {}
        self._error_notify_last: dict[str, float] = {}
        self._prev_dirty_counts: dict[str, int] = {}
        self._is_fetching = False
        self._last_fetch_at: str | None = None
        self._tasks: list[asyncio.Task[Any]] = []
        self._stop_event = asyncio.Event()
        self._watcher_restart = asyncio.Event()
        self._scan_lock = asyncio.Lock()

        # Callbacks injetados pela camada desktop (tray, toast, janela)
        self.on_notify: Callable[..., None] | None = None
        self.on_badge_change: Callable[[int, int], None] | None = None
        self.on_window_mode: Callable[[str, str | None], None] | None = None
        self.on_pick_folder: Callable[[], str | None] | None = None

    async def _warm_saved_profile(self) -> None:
        updated = await asyncio.to_thread(warm_saved_profile_sync)
        if updated and not is_authenticated():
            await self.broadcast_state()

    async def start(self) -> None:
        self._stop_event.clear()
        self._tasks.append(asyncio.create_task(self._warm_saved_profile(), name="gitwatch-profile-warm"))
        self._tasks.append(asyncio.create_task(self._poll_loop(), name="gitwatch-poll"))
        self._tasks.append(asyncio.create_task(self._watch_loop(), name="gitwatch-watch"))
        log_event("INFO", "STARTUP", "GitWatch iniciado em estado deslogado (aguardando autenticação).")

    async def stop(self) -> None:
        self._stop_event.set()
        self._watcher_restart.set()
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._tasks.clear()
        reset_session_account()
        log_event("INFO", "SHUTDOWN", "Monitoramento encerrado e credenciais da sessão limpas.")

    def _emit_log(self, level: str, action: str, message: str, repo_name: str | None = None) -> None:
        entry = log_event(level, action, message, repo_name)
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.ws.broadcast("log", entry))
        except RuntimeError:
            pass

    def resolve_repo(self, repo_id: str) -> tuple[Path, str]:
        entry = self._repo_registry.get(repo_id)
        if not entry:
            raise KeyError(f"Repositório não encontrado: {repo_id}")
        return entry

    def get_snapshot(self) -> dict[str, Any]:
        authed = is_authenticated()
        if not authed:
            return {
                "authenticated": False,
                "config": {
                    "monitoring_paused": bool(self.config.get("monitoring_paused", False)),
                    "poll_interval_seconds": int(self.config.get("poll_interval_seconds", 45)),
                    "in_app_toasts_enabled": bool(self.config.get("in_app_toasts_enabled", True)),
                    "window_mode": "panel",
                    "watched_folders": [],
                },
                "repos": [],
                "timeline": [],
                "account": get_account_public_status(),
                "ai": {
                    "provider": (self.config.get("ai") or {}).get("provider", "gemini"),
                    "model": (self.config.get("ai") or {}).get("model", "gemini-3.5-flash-lite"),
                    "language": (self.config.get("ai") or {}).get("language", "pt-BR"),
                    "ollama_url": (self.config.get("ai") or {}).get("ollama_url", "http://127.0.0.1:11434"),
                    "key_configured": False,
                    "key_masked": None,
                },
                "summary": {
                    "total_repos": 0,
                    "behind_repos": 0,
                    "behind_commits": 0,
                    "dirty_repos": 0,
                    "ahead_repos": 0,
                    "open_prs_count": 0,
                    "is_fetching": False,
                    "last_fetch_at": None,
                },
                "logs": [],
            }

        repos = sorted(
            self._repo_states.values(),
            key=lambda r: (
                0 if r.get("behind", 0) > 0 else 1,
                0 if r.get("dirty_count", 0) > 0 else 1,
                0 if r.get("open_prs_count", 0) > 0 else 1,
                r.get("name", "").lower(),
            ),
        )
        behind_repos = sum(1 for r in repos if r.get("behind", 0) > 0)
        behind_commits = sum(int(r.get("behind", 0)) for r in repos)
        dirty_repos = sum(1 for r in repos if r.get("dirty_count", 0) > 0)
        ahead_repos = sum(1 for r in repos if r.get("ahead", 0) > 0)
        ahead_commits = sum(int(r.get("ahead", 0)) for r in repos)
        open_prs_count = sum(int(r.get("open_prs_count", 0)) for r in repos)

        return {
            "authenticated": True,
            "config": self.config,
            "repos": repos,
            "timeline": self._timeline[:120],
            "account": get_account_public_status(),
            "ai": get_ai_public_status(self.config.get("ai", {})),
            "summary": {
                "total_repos": len(repos),
                "behind_repos": behind_repos,
                "behind_commits": behind_commits,
                "dirty_repos": dirty_repos,
                "ahead_repos": ahead_repos,
                "ahead_commits": ahead_commits,
                "open_prs_count": open_prs_count,
                "is_fetching": self._is_fetching,
                "last_fetch_at": self._last_fetch_at,
            },
            "logs": get_recent_logs(60),
        }

    def _notification_options(self) -> dict[str, Any]:
        return {
            "sound": str(self.config.get("notification_sound", "default")),
            "duration": str(self.config.get("notification_duration", "short")),
            "show_icon": bool(self.config.get("notification_show_icon", True)),
        }

    def _dispatch_toast(
        self,
        title: str,
        body: str,
        repo_id: str | None = None,
        category: str = "remote",
        force: bool = False,
    ) -> bool:
        if not self.on_notify:
            return False
        if not force:
            if not bool(self.config.get("notifications_enabled", True)):
                return False
            category_map = {
                "remote": "notify_on_remote_commits",
                "local": "notify_on_local_changes",
                "error": "notify_on_errors",
                "sync": "notify_on_sync_actions",
            }
            cfg_key = category_map.get(category)
            if cfg_key and not bool(self.config.get(cfg_key, category == "remote")):
                return False
        options = self._notification_options()
        options["tag"] = f"{category}-{repo_id or 'all'}"
        try:
            self.on_notify(title, body, repo_id, options)
            return True
        except TypeError:
            # Fallback para callbacks legados com apenas 3 argumentos
            try:
                self.on_notify(title, body, repo_id)
                return True
            except Exception:
                return False
        except Exception:
            return False

    def _notify_error_throttled(self, key: str, title: str, body: str, repo_id: str | None = None) -> None:
        if not bool(self.config.get("notifications_enabled", True)) or not bool(self.config.get("notify_on_errors", False)):
            return
        cooldown = max(15, int(self.config.get("notification_cooldown_seconds", 60)))
        now = time.monotonic()
        if now - self._error_notify_last.get(key, 0.0) < cooldown:
            return
        self._error_notify_last[key] = now
        self._dispatch_toast(title, body, repo_id, category="error")

    def _update_badge(self) -> None:
        if not self.on_badge_change:
            return
        behind_repos = sum(1 for r in self._repo_states.values() if r.get("behind", 0) > 0)
        dirty_repos = sum(1 for r in self._repo_states.values() if r.get("dirty_count", 0) > 0)
        try:
            self.on_badge_change(behind_repos, dirty_repos)
        except Exception:
            pass

    async def broadcast_state(self) -> None:
        self._update_badge()
        await self.ws.broadcast("state", self.get_snapshot())

    def _ignored_repo_set(self) -> set[str]:
        ignored: set[str] = set()
        for raw in self.config.get("ignored_repos", []):
            try:
                norm = str(Path(str(raw).strip()).expanduser().resolve()).rstrip("\\/").lower()
            except Exception:
                norm = str(raw).strip().rstrip("\\/").lower()
            if norm:
                ignored.add(norm)
        return ignored

    async def _discover_all(self) -> None:
        depth = int(self.config.get("scan_depth", 2))
        ignored = self._ignored_repo_set()
        new_registry: dict[str, tuple[Path, str]] = {}
        for raw_folder in list(self.config.get("watched_folders", [])):
            try:
                folder = normalize_folder_path(raw_folder)
            except ValueError:
                continue
            repos = await asyncio.to_thread(discover_git_repos, folder, depth)
            for repo_path in repos:
                norm_repo = str(repo_path.resolve()).rstrip("\\/").lower()
                if norm_repo in ignored:
                    continue
                rid = make_repo_id(repo_path)
                new_registry[rid] = (repo_path, str(folder))
        self._repo_registry = new_registry
        # Remove estados de repositórios que saíram das pastas monitoradas ou foram ocultados
        stale_ids = [rid for rid in self._repo_states if rid not in new_registry]
        for rid in stale_ids:
            self._repo_states.pop(rid, None)
            self._repo_prs.pop(rid, None)

    def _get_repo_github_slug(self, repo_id: str) -> tuple[str, str] | None:
        st = self._repo_states.get(repo_id) or {}
        return parse_github_slug(st.get("remote_url"))

    def _attach_prs_to_state(self, repo_id: str) -> None:
        st = self._repo_states.get(repo_id)
        if not st:
            return
        prs = list(self._repo_prs.get(repo_id) or [])
        st["open_prs"] = prs
        st["open_prs_count"] = len(prs)

    async def _refresh_repo_prs(self, repo_id: str, notify: bool = False) -> list[dict[str, Any]]:
        if not is_authenticated():
            self._repo_prs.pop(repo_id, None)
            self._attach_prs_to_state(repo_id)
            return []
        slug = self._get_repo_github_slug(repo_id)
        if not slug:
            self._repo_prs[repo_id] = []
            self._attach_prs_to_state(repo_id)
            return []
        owner, repo = slug
        try:
            prs = await asyncio.to_thread(list_repo_pull_requests_sync, owner, repo, "open", 30)
        except AccountError as exc:
            rname = self._repo_states.get(repo_id, {}).get("name", repo)
            self._emit_log("WARN", "PR_FETCH", str(exc), rname)
            return list(self._repo_prs.get(repo_id) or [])

        self._repo_prs[repo_id] = prs
        self._attach_prs_to_state(repo_id)

        # Idempotência para alertas de novos PRs abertos
        fresh_prs: list[dict[str, Any]] = []
        for pr in prs:
            key = f"{repo_id}:pr:{pr.get('number')}"
            if key not in self._notified_prs:
                self._notified_prs.add(key)
                fresh_prs.append(pr)

        if (
            fresh_prs
            and notify
            and self._initialized_notifications
            and bool(self.config.get("notifications_enabled", True))
            and bool(self.config.get("notify_on_remote_commits", True))
        ):
            rname = self._repo_states.get(repo_id, {}).get("name", repo)
            top = fresh_prs[0]
            if len(fresh_prs) == 1:
                body = f"#{top['number']} · {top['user_login']}: {top['title']}"
            else:
                body = f"{len(fresh_prs)} novos PRs abertos — #{top['number']}: {top['title']}"
            self._dispatch_toast(f"Novo Pull Request em {rname}", body, repo_id, category="remote")

        return prs

    def _annotate_timeline_with_prs(self) -> None:
        for commit in self._timeline:
            rid = commit.get("repo_id")
            prs = self._repo_prs.get(rid) or []
            if not prs:
                commit.pop("pr", None)
                continue
            commit_hash = commit.get("hash") or ""
            refs = commit.get("refs") or []
            normalized_refs: set[str] = set()
            for r in refs:
                cleaned = r.strip()
                if cleaned.startswith("HEAD -> "):
                    cleaned = cleaned[len("HEAD -> ") :].strip()
                if cleaned.startswith("origin/"):
                    cleaned = cleaned[len("origin/") :].strip()
                if cleaned:
                    normalized_refs.add(cleaned)

            matched_pr = None
            for pr in prs:
                head_sha = pr.get("head_sha") or ""
                head_ref = pr.get("head_ref") or ""
                if (head_sha and head_sha == commit_hash) or (head_ref and head_ref in normalized_refs):
                    matched_pr = {
                        "number": pr["number"],
                        "title": pr["title"],
                        "user_login": pr["user_login"],
                        "head_ref": pr["head_ref"],
                        "base_ref": pr["base_ref"],
                        "draft": pr.get("draft", False),
                        "html_url": pr.get("html_url", ""),
                    }
                    break
            if matched_pr:
                commit["pr"] = matched_pr
            else:
                commit.pop("pr", None)

    async def _refresh_single_repo(self, repo_id: str) -> None:
        repo_path, root_folder = self._repo_registry[repo_id]
        try:
            status = await get_repo_status(repo_id, repo_path, root_folder)
            self._repo_states[repo_id] = status
        except Exception as exc:
            self._repo_states[repo_id] = {
                "id": repo_id,
                "name": repo_path.name,
                "path": str(repo_path),
                "root_folder": root_folder,
                "color": "#ef4444",
                "remote_url": None,
                "is_github": False,
                "branch": "?",
                "upstream": None,
                "ahead": 0,
                "behind": 0,
                "staged_count": 0,
                "unstaged_count": 0,
                "untracked_count": 0,
                "conflicted_count": 0,
                "dirty_count": 0,
                "files": [],
                "last_commit": None,
                "error": str(exc),
            }
        self._attach_prs_to_state(repo_id)

    async def _rebuild_timeline(self) -> None:
        if not self._repo_registry:
            self._timeline = []
            return
        tasks = [
            get_repo_commits(rid, rpath.name, rpath, limit=25, include_remote=True)
            for rid, (rpath, _) in self._repo_registry.items()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        merged: list[dict[str, Any]] = []
        for res in results:
            if isinstance(res, list):
                merged.extend(res)
        merged.sort(key=lambda item: item.get("date", ""), reverse=True)
        self._timeline = merged[:150]
        self._annotate_timeline_with_prs()

    async def rescan_and_refresh(self, fetch_remote: bool = False) -> None:
        async with self._scan_lock:
            await self._discover_all()
            if fetch_remote:
                await self._fetch_all_internal(notify=True)
            else:
                await asyncio.gather(
                    *(self._refresh_single_repo(rid) for rid in list(self._repo_registry.keys())),
                    return_exceptions=True,
                )
                await self._rebuild_timeline()
                await self.broadcast_state()

    async def _fetch_all_internal(self, notify: bool = True) -> dict[str, Any]:
        from datetime import datetime

        if not self._repo_registry:
            self._last_fetch_at = datetime.now().strftime("%H:%M:%S")
            await self.broadcast_state()
            return {"ok": 0, "errors": 0}

        self._is_fetching = True
        await self.broadcast_state()
        ok_count = 0
        err_count = 0
        new_notifications: list[tuple[str, str, str]] = []

        async def _worker(rid: str, rpath: Path) -> None:
            nonlocal ok_count, err_count
            try:
                await fetch_repo(rid, rpath)
                ok_count += 1
            except GitError as exc:
                err_count += 1
                self._emit_log("WARN", "FETCH", str(exc), rpath.name)
                self._notify_error_throttled(
                    f"fetch:{rid}",
                    f"Falha no Fetch ({rpath.name})",
                    str(exc),
                    rid,
                )
            await self._refresh_single_repo(rid)
            await self._refresh_repo_prs(rid, notify=notify)
            # Atualiza linha de base local após fetch para não disparar falso alerta depois
            self._prev_dirty_counts[rid] = int(self._repo_states.get(rid, {}).get("dirty_count", 0))

            # Verifica commits novos vindos do GitHub (idempotência via _notified_hashes)
            incoming = await get_incoming_commits(rpath, limit=10)
            fresh = [c for c in incoming if f"{rid}:{c['hash']}" not in self._notified_hashes]
            for c in incoming:
                self._notified_hashes.add(f"{rid}:{c['hash']}")

            if (
                fresh
                and notify
                and self._initialized_notifications
                and bool(self.config.get("notifications_enabled", True))
                and bool(self.config.get("notify_on_remote_commits", True))
            ):
                top = fresh[0]
                if len(fresh) == 1:
                    body = f"{top['author']}: {top['subject']}"
                else:
                    body = f"{len(fresh)} novos commits — último: {top['subject']} ({top['author']})"
                new_notifications.append((rpath.name, f"Atualização em {rpath.name}", body, rid))

        try:
            await asyncio.gather(
                *(_worker(rid, rpath) for rid, (rpath, _) in list(self._repo_registry.items())),
                return_exceptions=True,
            )
            self._initialized_notifications = True
            self._last_fetch_at = datetime.now().strftime("%H:%M:%S")
            await self._rebuild_timeline()
        finally:
            self._is_fetching = False
            await self.broadcast_state()

        if new_notifications and self.on_notify:
            group_summary = bool(self.config.get("notification_group_summary", False))
            max_per_cycle = max(1, min(10, int(self.config.get("notification_max_per_cycle", 3))))
            if group_summary and len(new_notifications) > 1:
                names = ", ".join(item[0] for item in new_notifications[:3])
                extra = f" e mais {len(new_notifications) - 3}" if len(new_notifications) > 3 else ""
                self._dispatch_toast(
                    f"GitWatch — {len(new_notifications)} repositórios atualizados",
                    f"Novos commits em: {names}{extra}.",
                    None,
                    category="remote",
                )
            else:
                for _, title, body, rid in new_notifications[:max_per_cycle]:
                    self._dispatch_toast(title, body, rid, category="remote")
                if len(new_notifications) > max_per_cycle:
                    self._dispatch_toast(
                        "GitWatch — Mais atualizações",
                        f"Outros {len(new_notifications) - max_per_cycle} repositório(s) têm novos commits.",
                        None,
                        category="remote",
                    )

        return {"ok": ok_count, "errors": err_count}

    async def fetch_all(self) -> dict[str, Any]:
        if not is_authenticated():
            return {"ok": 0, "errors": 0}
        self._emit_log("INFO", "FETCH_ALL", "Verificando atualizações em todos os repositórios...")
        result = await self._fetch_all_internal(notify=True)
        self._emit_log("INFO", "FETCH_ALL", f"Concluído: {result['ok']} ok, {result['errors']} erro(s).")
        return result

    async def pull_all(self) -> dict[str, Any]:
        if not is_authenticated():
            return {"pulled": 0, "errors": 0, "message": "Autenticação necessária."}
        targets = [rid for rid, st in self._repo_states.items() if st.get("behind", 0) > 0]
        if not targets:
            return {"pulled": 0, "errors": 0, "message": "Todos os repositórios já estão atualizados."}
        pulled = 0
        errors = 0
        for rid in targets:
            rpath, _ = self.resolve_repo(rid)
            try:
                await pull_repo(rid, rpath)
                pulled += 1
                self._emit_log("INFO", "PULL", "Atualizado com sucesso.", rpath.name)
            except GitError as exc:
                errors += 1
                self._emit_log("ERROR", "PULL", str(exc), rpath.name)
            await self._refresh_single_repo(rid)
        await self._rebuild_timeline()
        await self.broadcast_state()
        if errors > 0:
            self._dispatch_toast("GitWatch — Pull All com erro", f"{pulled} atualizado(s), {errors} erro(s).", None, category="error")
        elif pulled > 0:
            self._dispatch_toast("GitWatch — Pull All concluído", f"{pulled} repositório(s) atualizado(s).", None, category="sync")
        return {"pulled": pulled, "errors": errors, "message": f"Pull concluído: {pulled} ok, {errors} erro(s)."}

    async def push_all(self) -> dict[str, Any]:
        if not is_authenticated():
            return {"pushed": 0, "errors": 0, "message": "Autenticação necessária."}
        targets = [rid for rid, st in self._repo_states.items() if st.get("ahead", 0) > 0]
        if not targets:
            return {"pushed": 0, "errors": 0, "message": "Nenhum commit pendente para enviar."}
        pushed = 0
        errors = 0
        for rid in targets:
            rpath, _ = self.resolve_repo(rid)
            try:
                await push_repo(rid, rpath)
                pushed += 1
                self._emit_log("INFO", "PUSH", "Enviado (push) com sucesso.", rpath.name)
            except GitError as exc:
                errors += 1
                self._emit_log("ERROR", "PUSH", str(exc), rpath.name)
            await self._refresh_single_repo(rid)
        await self._rebuild_timeline()
        await self.broadcast_state()
        if errors > 0:
            self._dispatch_toast("GitWatch — Push All com erro", f"{pushed} enviado(s), {errors} erro(s).", None, category="error")
        elif pushed > 0:
            self._dispatch_toast("GitWatch — Push All concluído", f"{pushed} repositório(s) enviado(s) ao remoto.", None, category="sync")
        return {"pushed": pushed, "errors": errors, "message": f"Push concluído: {pushed} ok, {errors} erro(s)."}

    # --- Ações por repositório ---
    async def action_fetch_repo(self, repo_id: str) -> str:
        rpath, _ = self.resolve_repo(repo_id)
        try:
            msg = await fetch_repo(repo_id, rpath)
        except GitError as exc:
            self._dispatch_toast(f"Falha no Fetch ({rpath.name})", str(exc), repo_id, category="error")
            raise
        await self._refresh_single_repo(repo_id)
        await self._refresh_repo_prs(repo_id, notify=False)
        await self._rebuild_timeline()
        await self.broadcast_state()
        self._emit_log("INFO", "FETCH", msg, rpath.name)
        return msg

    async def action_pull_repo(self, repo_id: str) -> str:
        rpath, _ = self.resolve_repo(repo_id)
        try:
            msg = await pull_repo(repo_id, rpath)
        except GitError as exc:
            self._dispatch_toast(f"Falha no Pull ({rpath.name})", str(exc), repo_id, category="error")
            raise
        await self._refresh_single_repo(repo_id)
        await self._rebuild_timeline()
        await self.broadcast_state()
        self._emit_log("INFO", "PULL", msg, rpath.name)
        self._dispatch_toast(f"Pull concluído ({rpath.name})", msg, repo_id, category="sync")
        return msg

    async def action_push_repo(self, repo_id: str) -> str:
        rpath, _ = self.resolve_repo(repo_id)
        try:
            msg = await push_repo(repo_id, rpath)
        except GitError as exc:
            self._dispatch_toast(f"Falha no Push ({rpath.name})", str(exc), repo_id, category="error")
            raise
        await self._refresh_single_repo(repo_id)
        await self._rebuild_timeline()
        await self.broadcast_state()
        self._emit_log("INFO", "PUSH", msg, rpath.name)
        self._dispatch_toast(f"Push concluído ({rpath.name})", msg, repo_id, category="sync")
        return msg

    async def action_stage(self, repo_id: str, paths: list[str], stage_all: bool) -> None:
        rpath, _ = self.resolve_repo(repo_id)
        await stage_files(repo_id, rpath, paths, stage_all)
        await self._refresh_single_repo(repo_id)
        await self.broadcast_state()

    async def action_unstage(self, repo_id: str, paths: list[str], unstage_all: bool) -> None:
        rpath, _ = self.resolve_repo(repo_id)
        await unstage_files(repo_id, rpath, paths, unstage_all)
        await self._refresh_single_repo(repo_id)
        await self.broadcast_state()

    async def action_commit(self, repo_id: str, message: str, stage_all: bool, push_after: bool) -> dict[str, str]:
        rpath, _ = self.resolve_repo(repo_id)
        try:
            res = await commit_repo(repo_id, rpath, message, stage_all, push_after)
        except GitError as exc:
            self._dispatch_toast(f"Falha no Commit ({rpath.name})", str(exc), repo_id, category="error")
            raise
        self._emit_log(
            "INFO",
            "COMMIT_PUSH" if push_after else "COMMIT",
            f"Commit: {message[:80]}",
            rpath.name,
        )
        await self._refresh_single_repo(repo_id)
        self._prev_dirty_counts[repo_id] = int(self._repo_states.get(repo_id, {}).get("dirty_count", 0))
        await self._rebuild_timeline()
        await self.broadcast_state()
        if push_after:
            self._dispatch_toast(f"Commit & Push ({rpath.name})", message[:120], repo_id, category="sync")
        return res

    async def action_get_diff(self, repo_id: str, file_path: str | None = None, staged: bool = False) -> str:
        rpath, _ = self.resolve_repo(repo_id)
        return await get_file_diff(rpath, file_path, staged)

    async def action_get_commits(self, repo_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rpath, _ = self.resolve_repo(repo_id)
        return await get_repo_commits(repo_id, rpath.name, rpath, limit=limit, include_remote=True)

    # --- Pull Requests (GitHub API) ---
    def _require_repo_github_slug(self, repo_id: str) -> tuple[Path, str, str]:
        rpath, _ = self.resolve_repo(repo_id)
        slug = self._get_repo_github_slug(repo_id)
        if not slug:
            raise GitError("Este repositório não está vinculado ao GitHub.")
        return rpath, slug[0], slug[1]

    async def action_list_repo_prs(self, repo_id: str, refresh: bool = False) -> list[dict[str, Any]]:
        self._require_repo_github_slug(repo_id)
        if refresh or repo_id not in self._repo_prs:
            prs = await self._refresh_repo_prs(repo_id, notify=False)
            self._annotate_timeline_with_prs()
            await self.broadcast_state()
            return prs
        return list(self._repo_prs.get(repo_id) or [])

    async def action_get_pr_detail(self, repo_id: str, pr_number: int) -> dict[str, Any]:
        _, owner, repo = self._require_repo_github_slug(repo_id)
        detail = await asyncio.to_thread(get_repo_pull_request_sync, owner, repo, pr_number)
        return detail

    async def action_merge_pr(
        self,
        repo_id: str,
        pr_number: int,
        merge_method: str = "merge",
        commit_title: str | None = None,
        sync_local: bool = True,
    ) -> dict[str, Any]:
        rpath, owner, repo = self._require_repo_github_slug(repo_id)
        pr_info = await asyncio.to_thread(get_repo_pull_request_sync, owner, repo, pr_number)
        base_ref = str(pr_info.get("base_ref") or "main")
        pr_title = str(pr_info.get("title") or f"PR #{pr_number}")

        merge_res = await asyncio.to_thread(
            merge_repo_pull_request_sync,
            owner,
            repo,
            pr_number,
            merge_method,
            commit_title,
        )
        self._emit_log(
            "INFO",
            "PR_MERGE",
            f"PR #{pr_number} ({merge_method}) mesclado em {base_ref}: {pr_title[:80]}",
            rpath.name,
        )

        # Fetch para trazer o commit de merge ao remoto local
        fetch_ok = False
        try:
            await fetch_repo(repo_id, rpath)
            fetch_ok = True
        except GitError as exc:
            self._emit_log("WARN", "PR_FETCH_AFTER_MERGE", str(exc), rpath.name)

        await self._refresh_single_repo(repo_id)
        pulled_local = False
        sync_note = f"PR #{pr_number} mesclado em {base_ref} no GitHub."

        if sync_local and fetch_ok:
            st = self._repo_states.get(repo_id) or {}
            local_branch = str(st.get("branch") or "")
            dirty_count = int(st.get("dirty_count") or 0)
            if local_branch == base_ref and dirty_count == 0:
                try:
                    await pull_repo(repo_id, rpath)
                    pulled_local = True
                    sync_note = f"PR #{pr_number} mesclado e '{base_ref}' local sincronizada!"
                    self._emit_log("INFO", "PR_SYNC_LOCAL", f"Branch '{base_ref}' atualizada (pull) após merge do PR #{pr_number}.", rpath.name)
                except GitError as exc:
                    sync_note = f"PR #{pr_number} mesclado, mas pull falhou: {exc}"
                    self._emit_log("WARN", "PR_SYNC_LOCAL", str(exc), rpath.name)
            elif local_branch != base_ref:
                sync_note = f"PR #{pr_number} mesclado! (Local está em '{local_branch}', não em '{base_ref}' — fetch realizado.)"
            else:
                sync_note = f"PR #{pr_number} mesclado! (Há {dirty_count} arquivo(s) local(is) pendente(s) — faça commit/pull quando quiser.)"

        await self._refresh_repo_prs(repo_id, notify=False)
        await self._refresh_single_repo(repo_id)
        await self._rebuild_timeline()
        await self.broadcast_state()
        self._dispatch_toast(f"PR #{pr_number} mesclado ({rpath.name})", sync_note, repo_id, category="sync")
        return {
            "merged": bool(merge_res.get("merged", True)),
            "sha": merge_res.get("sha", ""),
            "pulled_local": pulled_local,
            "base_ref": base_ref,
            "message": sync_note,
            "state": self.get_snapshot(),
        }

    async def action_update_pr_branch(self, repo_id: str, pr_number: int) -> dict[str, Any]:
        rpath, owner, repo = self._require_repo_github_slug(repo_id)
        res = await asyncio.to_thread(update_repo_pull_request_branch_sync, owner, repo, pr_number)
        self._emit_log("INFO", "PR_UPDATE_BRANCH", f"Branch do PR #{pr_number} atualizada com a base.", rpath.name)
        try:
            await fetch_repo(repo_id, rpath)
        except GitError:
            pass
        await self._refresh_repo_prs(repo_id, notify=False)
        await self._rebuild_timeline()
        await self.broadcast_state()
        return {
            "message": res.get("message") or f"Branch do PR #{pr_number} atualizada com sucesso.",
            "state": self.get_snapshot(),
        }

    async def action_close_pr(self, repo_id: str, pr_number: int) -> dict[str, Any]:
        rpath, owner, repo = self._require_repo_github_slug(repo_id)
        closed = await asyncio.to_thread(close_repo_pull_request_sync, owner, repo, pr_number)
        self._emit_log("INFO", "PR_CLOSE", f"PR #{pr_number} fechado sem merge.", rpath.name)
        await self._refresh_repo_prs(repo_id, notify=False)
        await self._rebuild_timeline()
        await self.broadcast_state()
        return {
            "pr": closed,
            "message": f"PR #{pr_number} fechado no GitHub.",
            "state": self.get_snapshot(),
        }

    # --- Conta GitHub e Commit por IA ---
    async def action_login_github(
        self,
        token: str | None = None,
        use_saved: bool = False,
        save_to_env: bool = True,
    ) -> dict[str, Any]:
        if use_saved:
            meta = await login_with_saved_token()
            storage_msg = "usando token salvo no .env"
        else:
            if not token:
                raise ValueError("Informe o token GitHub ou use o token salvo no .env.")
            meta = await login_with_token(token, save_to_env=save_to_env)
            storage_msg = "salvo no .env local" if meta.get("mode") == "env" else "apenas nesta sessão"
        self._emit_log("INFO", "ACCOUNT_LOGIN", f"Sessão GitHub iniciada ({storage_msg}): @{meta.get('login')}")
        self._watcher_restart.set()
        await self.rescan_and_refresh(fetch_remote=True)
        return self.get_snapshot()

    async def action_logout_github(
        self,
        clear_gcm: bool = False,
        remove_saved_token: bool = False,
    ) -> dict[str, Any]:
        prev_login = get_account_public_status().get("login")
        result = logout_github(clear_gcm=clear_gcm, remove_saved_token=remove_saved_token)
        self._repo_registry.clear()
        self._repo_states.clear()
        self._repo_prs.clear()
        self._timeline.clear()
        self._notified_hashes.clear()
        self._notified_prs.clear()
        self._initialized_notifications = False
        self._local_notify_last.clear()
        self._error_notify_last.clear()
        self._prev_dirty_counts.clear()
        self._last_fetch_at = None
        self._watcher_restart.set()
        details: list[str] = []
        if result.get("env_removed"):
            details.append("token removido do .env")
        if result.get("gcm_cleared"):
            details.append("cache GCM limpo")
        suffix = f" ({', '.join(details)})." if details else "."
        self._emit_log(
            "INFO",
            "ACCOUNT_LOGOUT",
            f"Sessão GitHub encerrada{f' (@{prev_login})' if prev_login else ''}{suffix}",
        )
        if self.on_window_mode:
            self.on_window_mode("panel", None)
        await self.broadcast_state()
        return self.get_snapshot()

    async def action_remove_saved_github_token(self) -> dict[str, Any]:
        remove_saved_github_token()
        self._emit_log("INFO", "ACCOUNT_ENV_CLEAR", "Token GitHub salvo removido do arquivo .env local.")
        await self.broadcast_state()
        return self.get_snapshot()

    async def action_list_github_repos(self, query: str | None = None) -> list[dict[str, Any]]:
        items = await asyncio.to_thread(list_github_repos_sync, query, 100)
        # Marca quais repositórios já estão sendo monitorados localmente (por remote origin)
        monitored_slugs: set[str] = set()
        for st in self._repo_states.values():
            raw = str(st.get("remote_url") or "").strip()
            if not raw:
                continue
            slug = ""
            if raw.startswith("git@github.com:"):
                slug = raw[len("git@github.com:") :].removesuffix(".git").strip("/").lower()
            else:
                try:
                    _, owner, rname = validate_github_clone_url(raw)
                    slug = f"{owner}/{rname}".lower()
                except GitError:
                    slug = ""
            if slug:
                monitored_slugs.add(slug)

        for item in items:
            full_name = str(item.get("full_name") or "").lower()
            item["already_monitored"] = bool(full_name and full_name in monitored_slugs)
        return items

    def _is_path_already_watched(self, target_dir: Path) -> bool:
        depth = int(self.config.get("scan_depth", 2))
        resolved_target = target_dir.resolve()
        for raw_folder in self.config.get("watched_folders", []):
            try:
                root = normalize_folder_path(raw_folder)
                rel = resolved_target.relative_to(root)
                if len(rel.parts) <= depth:
                    return True
            except Exception:
                continue
        return False

    async def action_clone_github_repo(
        self,
        clone_url: str,
        destination_dir: str,
        folder_name: str | None = None,
        monitor_mode: str = "repo",
    ) -> dict[str, Any]:
        dest_path = normalize_folder_path(destination_dir)
        cloned = await clone_github_repo(
            raw_url=clone_url,
            destination_dir=dest_path,
            folder_name=folder_name,
        )
        target_dir = Path(cloned["path"]).resolve()
        self._emit_log(
            "INFO",
            "GITHUB_CLONE",
            f"Repositório clonado em {target_dir}",
            cloned["full_name"],
        )

        added_folder: str | None = None
        if monitor_mode in {"repo", "parent"}:
            # Se o usuário clonou novamente um repo que estava oculto, restaura-o automaticamente
            target_norm = str(target_dir).rstrip("\\/").lower()
            ignored_list = list(self.config.get("ignored_repos", []))
            new_ignored = [p for p in ignored_list if self._norm_path_key(p) != target_norm]
            if len(new_ignored) != len(ignored_list):
                self.config["ignored_repos"] = new_ignored
                save_config(self.config)

            if self._is_path_already_watched(target_dir):
                self._watcher_restart.set()
                await self.rescan_and_refresh(fetch_remote=False)
            else:
                watch_target = str(dest_path if monitor_mode == "parent" else target_dir)
                folders = list(self.config.get("watched_folders", []))
                if watch_target.lower() not in {f.lower() for f in folders}:
                    folders.append(watch_target)
                    self.config["watched_folders"] = folders
                    save_config(self.config)
                    added_folder = watch_target
                    self._emit_log("INFO", "FOLDER_ADD", f"Pasta adicionada após clone: {watch_target}")
                self._watcher_restart.set()
                await self.rescan_and_refresh(fetch_remote=False)

        self._dispatch_toast(
            f"Clone concluído ({cloned['name']})",
            f"Salvo em {target_dir}",
            None,
            category="sync",
        )
        return {
            "cloned": cloned,
            "added_folder": added_folder,
            "state": self.get_snapshot(),
        }

    async def action_update_ai(self, updates: dict[str, Any]) -> dict[str, Any]:
        ai_cfg = dict(self.config.get("ai") or {})
        provider = updates.get("provider") or ai_cfg.get("provider", "gemini")
        if updates.get("provider") and updates["provider"] != ai_cfg.get("provider"):
            ai_cfg["provider"] = updates["provider"]
            if not updates.get("model"):
                ai_cfg["model"] = DEFAULT_MODELS.get(provider, "gemini-2.5-flash")
        if updates.get("model"):
            ai_cfg["model"] = updates["model"].strip()
        if updates.get("language"):
            ai_cfg["language"] = updates["language"]
        if updates.get("ollama_url"):
            ai_cfg["ollama_url"] = updates["ollama_url"].strip()

        if updates.get("remove_key"):
            remove_ai_api_key(provider)
            self._emit_log("INFO", "AI_CONFIG", f"Chave de API removida do .env local ({provider}).")
        elif updates.get("api_key"):
            save_ai_api_key(provider, updates["api_key"])
            self._emit_log("INFO", "AI_CONFIG", f"Chave de API salva no arquivo local .env ({provider}).")

        self.config["ai"] = ai_cfg
        save_config(self.config)
        await self.broadcast_state()
        return self.get_snapshot()

    async def action_list_ai_models(
        self,
        provider: str,
        api_key: str | None = None,
        ollama_url: str | None = None,
    ) -> dict[str, Any]:
        ai_cfg = dict(self.config.get("ai") or {})
        return await list_available_models(
            provider=provider,
            ai_cfg=ai_cfg,
            override_api_key=api_key,
            override_ollama_url=ollama_url,
        )

    async def action_generate_commit_message(self, repo_id: str) -> str:
        rpath, _ = self.resolve_repo(repo_id)
        status = self._repo_states.get(repo_id) or await get_repo_status(repo_id, rpath, str(rpath.parent))
        files = list(status.get("files") or [])
        if not files:
            raise GitError("Não há arquivos alterados para gerar mensagem de commit.")

        ai_cfg = self.config.get("ai") or {}
        provider = ai_cfg.get("provider", "gemini")

        # Coleta diff apenas dos arquivos seguros (evita enviar .env, chaves, etc. para nuvem)
        chunks: list[str] = []
        total_len = 0
        for f in files[:25]:
            fpath = f.get("path", "")
            if provider != "ollama" and is_sensitive_file(fpath):
                continue
            if total_len >= 10000:
                break
            try:
                part = await get_file_diff(rpath, fpath, staged=bool(f.get("staged")))
                if part.strip():
                    snippet = part[:3000]
                    chunks.append(snippet)
                    total_len += len(snippet)
            except GitError:
                continue

        diff_text = "\n\n".join(chunks)
        message = await generate_commit_message(rpath.name, files, diff_text, ai_cfg)
        self._emit_log("INFO", "AI_COMMIT", f"Mensagem gerada via {provider}.", rpath.name)
        return message

    def _norm_path_key(self, raw_path: str) -> str:
        try:
            return str(Path(str(raw_path).strip()).expanduser().resolve()).rstrip("\\/").lower()
        except Exception:
            return str(raw_path).strip().rstrip("\\/").lower()

    # --- Gerenciamento de pastas, remoção individual e configurações ---
    async def add_folder(self, raw_path: str) -> dict[str, Any]:
        folder = normalize_folder_path(raw_path)
        folder_str = str(folder)
        folder_key = self._norm_path_key(folder_str)
        folders = list(self.config.get("watched_folders", []))
        changed = False
        # Se o usuário adicionou explicitamente um repositório que estava oculto, restaura-o
        ignored = list(self.config.get("ignored_repos", []))
        new_ignored = [p for p in ignored if self._norm_path_key(p) != folder_key]
        if len(new_ignored) != len(ignored):
            self.config["ignored_repos"] = new_ignored
            changed = True
        if folder_key not in {self._norm_path_key(f) for f in folders}:
            folders.append(folder_str)
            self.config["watched_folders"] = folders
            changed = True
            self._emit_log("INFO", "FOLDER_ADD", f"Pasta adicionada: {folder_str}")
        if changed:
            save_config(self.config)
            self._watcher_restart.set()
            await self.rescan_and_refresh(fetch_remote=True)
        return self.get_snapshot()

    async def action_remove_repo(self, repo_id: str) -> dict[str, Any]:
        """
        Remove um repositório da lista de monitoramento (SEM apagar arquivos do disco).
        - Se o próprio repositório estiver em watched_folders, remove essa entrada.
        - Se vier de uma pasta pai monitorada, adiciona-o em ignored_repos para não afetar os demais.
        """
        repo_path, _ = self.resolve_repo(repo_id)
        repo_str = str(repo_path.resolve())
        repo_key = self._norm_path_key(repo_str)

        folders = list(self.config.get("watched_folders", []))
        kept_folders = [f for f in folders if self._norm_path_key(f) != repo_key]
        removed_direct = len(kept_folders) != len(folders)

        if removed_direct:
            self.config["watched_folders"] = kept_folders
            action_desc = "entrada direta removida de pastas monitoradas"
        else:
            ignored = list(self.config.get("ignored_repos", []))
            if repo_key not in {self._norm_path_key(p) for p in ignored}:
                ignored.append(repo_str)
                self.config["ignored_repos"] = ignored
            action_desc = "ocultado da lista (pasta pai mantida)"

        save_config(self.config)
        self._prev_dirty_counts.pop(repo_id, None)
        self._local_notify_last.pop(repo_id, None)
        self._error_notify_last.pop(repo_id, None)
        self._emit_log("INFO", "REPO_REMOVE", f"Repositório removido do monitoramento ({action_desc}).", repo_path.name)
        self._watcher_restart.set()
        await self.rescan_and_refresh(fetch_remote=False)
        return self.get_snapshot()

    async def action_restore_ignored_repo(self, raw_path: str) -> dict[str, Any]:
        target_key = self._norm_path_key(raw_path)
        ignored = list(self.config.get("ignored_repos", []))
        new_ignored = [p for p in ignored if self._norm_path_key(p) != target_key]
        if len(new_ignored) != len(ignored):
            self.config["ignored_repos"] = new_ignored
            save_config(self.config)
            self._emit_log("INFO", "REPO_RESTORE", f"Repositório restaurado no monitoramento: {raw_path}")
            self._watcher_restart.set()
            await self.rescan_and_refresh(fetch_remote=False)
        return self.get_snapshot()

    async def remove_folder(self, raw_path: str) -> dict[str, Any]:
        target_raw = raw_path.strip().rstrip("\\/").lower()
        try:
            target_resolved = str(Path(raw_path.strip()).expanduser().resolve()).rstrip("\\/").lower()
        except Exception:
            target_resolved = target_raw

        def _matches(entry: str) -> bool:
            cand_raw = entry.strip().rstrip("\\/").lower()
            if cand_raw == target_raw or cand_raw == target_resolved:
                return True
            try:
                cand_res = str(Path(entry.strip()).expanduser().resolve()).rstrip("\\/").lower()
                return cand_res == target_resolved or cand_res == target_raw
            except Exception:
                return False

        folders = [f for f in self.config.get("watched_folders", []) if not _matches(f)]
        self.config["watched_folders"] = folders
        save_config(self.config)
        self._emit_log("INFO", "FOLDER_REMOVE", f"Pasta removida: {raw_path}")
        self._watcher_restart.set()
        await self.rescan_and_refresh(fetch_remote=False)
        return self.get_snapshot()

    async def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        changed = False
        depth_changed = False
        for key, value in updates.items():
            if value is not None and self.config.get(key) != value:
                self.config[key] = value
                changed = True
                if key == "scan_depth":
                    depth_changed = True
        if changed:
            save_config(self.config)
            self._emit_log("INFO", "SETTINGS", f"Configurações atualizadas: {', '.join(k for k, v in updates.items() if v is not None)}")
            if depth_changed:
                self._watcher_restart.set()
                await self.rescan_and_refresh(fetch_remote=False)
            else:
                await self.broadcast_state()
        return self.get_snapshot()

    async def action_test_notification(self) -> dict[str, Any]:
        sound = str(self.config.get("notification_sound", "default"))
        duration = str(self.config.get("notification_duration", "short"))
        sent = self._dispatch_toast(
            "GitWatch — Teste de Notificação",
            f"Notificação do Windows funcionando! (Som: {sound}, Duração: {duration}).",
            None,
            category="test",
            force=True,
        )
        self._emit_log("INFO", "NOTIF_TEST", f"Notificação de teste disparada (enviada={sent}).")
        return {
            "sent": sent,
            "notifications_enabled": bool(self.config.get("notifications_enabled", True)),
            "message": (
                "Notificação de teste enviada para o Windows."
                if sent
                else "Subsistema de notificações desktop indisponível neste modo."
            ),
        }

    # --- Loops em background ---
    async def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            interval = max(10, int(self.config.get("poll_interval_seconds", 45)))
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
                break
            except asyncio.TimeoutError:
                pass
            if (
                is_authenticated()
                and self.config.get("auto_fetch_enabled", True)
                and not self.config.get("monitoring_paused", False)
            ):
                if self._repo_registry:
                    await self._fetch_all_internal(notify=True)

    async def _watch_loop(self) -> None:
        """Observa alterações locais nas pastas monitoradas com debounce."""
        while not self._stop_event.is_set():
            self._watcher_restart.clear()
            paths = [str(p) for p, _ in self._repo_registry.values() if p.exists()] if is_authenticated() else []
            if not paths:
                await self._watcher_restart.wait()
                continue

            def _watch_filter(_, raw_path: str) -> bool:
                parts = Path(raw_path).parts
                return not any(part in _WATCH_IGNORE_PARTS for part in parts)

            try:
                async for changes in awatch(
                    *paths,
                    watch_filter=_watch_filter,
                    debounce=900,
                    step=300,
                    stop_event=self._watcher_restart,
                ):
                    if self._stop_event.is_set():
                        break
                    affected: set[str] = set()
                    for _, changed_file in changes:
                        cp = Path(changed_file).resolve()
                        for rid, (rpath, _) in self._repo_registry.items():
                            try:
                                cp.relative_to(rpath.resolve())
                                affected.add(rid)
                                break
                            except ValueError:
                                continue
                    if affected:
                        await asyncio.gather(
                            *(self._refresh_single_repo(rid) for rid in affected),
                            return_exceptions=True,
                        )
                        now = time.monotonic()
                        cooldown = max(15, int(self.config.get("notification_cooldown_seconds", 60)))
                        can_notify_local = (
                            bool(self.config.get("notifications_enabled", True))
                            and bool(self.config.get("notify_on_local_changes", False))
                            and not bool(self.config.get("monitoring_paused", False))
                        )
                        for rid in affected:
                            st = self._repo_states.get(rid)
                            if not st:
                                continue
                            curr_dirty = int(st.get("dirty_count", 0))
                            prev_dirty = self._prev_dirty_counts.get(rid)
                            self._prev_dirty_counts[rid] = curr_dirty
                            if not can_notify_local or prev_dirty is None or curr_dirty <= 0:
                                continue
                            turned_dirty = prev_dirty == 0 and curr_dirty > 0
                            grew_dirty = curr_dirty > prev_dirty
                            if (turned_dirty or grew_dirty) and (now - self._local_notify_last.get(rid, 0.0) >= cooldown):
                                self._local_notify_last[rid] = now
                                rname = st.get("name", "Repositório")
                                self._dispatch_toast(
                                    f"Alterações locais em {rname}",
                                    f"{curr_dirty} arquivo(s) pendente(s) para commit.",
                                    rid,
                                    category="local",
                                )
                        await self.broadcast_state()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._emit_log("WARN", "WATCHER", f"Watcher local reiniciando: {exc}")
                await asyncio.sleep(2.0)
