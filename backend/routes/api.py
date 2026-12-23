from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status

from backend.core.audit import get_recent_logs
from backend.core.config import APP_NAME, APP_VERSION
from backend.core.security import require_session_token, verify_token_value
from backend.schemas.models import (
    AccountLoginRequest,
    AccountLogoutRequest,
    AIModelsRequest,
    AISettingsRequest,
    CommitRequest,
    FolderCreateRequest,
    FolderDeleteRequest,
    GithubCloneRequest,
    IgnoredRepoRestoreRequest,
    PRMergeRequest,
    SettingsUpdateRequest,
    StageRequest,
    WindowModeRequest,
)
from backend.services.account_service import AccountError, is_authenticated
from backend.services.ai_service import AIError
from backend.services.git_service import GitError
from backend.services.monitor_service import MonitorService
from backend.services.ws_manager import ConnectionManager


def build_api_router(monitor: MonitorService, ws_manager: ConnectionManager) -> APIRouter:
    router = APIRouter()

    @router.get("/api/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "app": APP_NAME,
            "version": APP_VERSION,
            "repos": len(monitor._repo_registry),
        }

    async def require_authenticated() -> None:
        if not is_authenticated():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sessão não autenticada. Faça login com sua conta GitHub primeiro.",
            )

    session_only = [Depends(require_session_token)]
    protected = [Depends(require_session_token), Depends(require_authenticated)]

    @router.get("/api/state", dependencies=session_only)
    async def get_state() -> dict[str, object]:
        return monitor.get_snapshot()

    @router.get("/api/logs", dependencies=protected)
    async def get_logs(limit: int = Query(default=60, ge=1, le=250)) -> dict[str, object]:
        return {"logs": get_recent_logs(limit)}

    @router.get("/api/repos/{repo_id}/diff", dependencies=protected)
    async def repo_diff(
        repo_id: str,
        path: str | None = Query(default=None, max_length=500),
        staged: bool = Query(default=False),
    ) -> dict[str, str]:
        try:
            diff_text = await monitor.action_get_diff(repo_id, path, staged)
            return {"diff": diff_text}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/api/repos/{repo_id}/commits", dependencies=protected)
    async def repo_commits(
        repo_id: str,
        limit: int = Query(default=50, ge=1, le=100),
    ) -> dict[str, object]:
        try:
            items = await monitor.action_get_commits(repo_id, limit)
            return {"commits": items}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/api/repos/{repo_id}/prs", dependencies=protected)
    async def repo_prs(
        repo_id: str,
        refresh: bool = Query(default=False),
    ) -> dict[str, object]:
        try:
            prs = await monitor.action_list_repo_prs(repo_id, refresh=refresh)
            return {"prs": prs}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (GitError, AccountError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/api/repos/{repo_id}/prs/{pr_number}", dependencies=protected)
    async def repo_pr_detail(repo_id: str, pr_number: int) -> dict[str, object]:
        try:
            pr = await monitor.action_get_pr_detail(repo_id, pr_number)
            return {"pr": pr}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (GitError, AccountError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/prs/{pr_number}/merge", dependencies=protected)
    async def repo_pr_merge(repo_id: str, pr_number: int, body: PRMergeRequest) -> dict[str, object]:
        try:
            return await monitor.action_merge_pr(
                repo_id=repo_id,
                pr_number=pr_number,
                merge_method=body.merge_method,
                commit_title=body.commit_title,
                sync_local=body.sync_local,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (GitError, AccountError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/prs/{pr_number}/update-branch", dependencies=protected)
    async def repo_pr_update_branch(repo_id: str, pr_number: int) -> dict[str, object]:
        try:
            return await monitor.action_update_pr_branch(repo_id, pr_number)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (GitError, AccountError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/prs/{pr_number}/close", dependencies=protected)
    async def repo_pr_close(repo_id: str, pr_number: int) -> dict[str, object]:
        try:
            return await monitor.action_close_pr(repo_id, pr_number)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (GitError, AccountError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/fetch", dependencies=protected)
    async def repo_fetch(repo_id: str) -> dict[str, str]:
        try:
            msg = await monitor.action_fetch_repo(repo_id)
            return {"message": msg}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/pull", dependencies=protected)
    async def repo_pull(repo_id: str) -> dict[str, str]:
        try:
            msg = await monitor.action_pull_repo(repo_id)
            return {"message": msg}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/push", dependencies=protected)
    async def repo_push(repo_id: str) -> dict[str, str]:
        try:
            msg = await monitor.action_push_repo(repo_id)
            return {"message": msg}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/stage", dependencies=protected)
    async def repo_stage(repo_id: str, body: StageRequest) -> dict[str, str]:
        try:
            await monitor.action_stage(repo_id, body.paths, body.all)
            return {"message": "Arquivos adicionados ao stage."}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/unstage", dependencies=protected)
    async def repo_unstage(repo_id: str, body: StageRequest) -> dict[str, str]:
        try:
            await monitor.action_unstage(repo_id, body.paths, body.all)
            return {"message": "Arquivos removidos do stage."}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/repos/{repo_id}/commit", dependencies=protected)
    async def repo_commit(repo_id: str, body: CommitRequest) -> dict[str, object]:
        try:
            result = await monitor.action_commit(
                repo_id,
                body.message,
                body.stage_all,
                body.push_after,
            )
            return {"result": result, "message": "Commit realizado com sucesso." + (" Push concluído!" if body.push_after else "")}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/actions/fetch-all", dependencies=protected)
    async def fetch_all() -> dict[str, object]:
        return await monitor.fetch_all()

    @router.post("/api/actions/pull-all", dependencies=protected)
    async def pull_all() -> dict[str, object]:
        return await monitor.pull_all()

    @router.post("/api/actions/push-all", dependencies=protected)
    async def push_all() -> dict[str, object]:
        return await monitor.push_all()

    @router.post("/api/repos/{repo_id}/remove", dependencies=protected)
    async def repo_remove(repo_id: str) -> dict[str, object]:
        try:
            state = await monitor.action_remove_repo(repo_id)
            return {"message": "Repositório removido da lista de monitoramento.", "state": state}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/repos/restore", dependencies=protected)
    async def repo_restore(body: IgnoredRepoRestoreRequest) -> dict[str, object]:
        state = await monitor.action_restore_ignored_repo(body.path)
        return {"message": "Repositório restaurado na lista.", "state": state}

    @router.post("/api/folders", dependencies=protected)
    async def add_folder(body: FolderCreateRequest) -> dict[str, object]:
        try:
            return await monitor.add_folder(body.path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/api/folders", dependencies=protected)
    async def remove_folder(
        body: FolderDeleteRequest | None = None,
        path: str | None = Query(default=None, min_length=2, max_length=500),
    ) -> dict[str, object]:
        target = body.path if body else path
        if not target:
            raise HTTPException(status_code=400, detail="Informe o caminho da pasta a remover.")
        return await monitor.remove_folder(target)

    @router.post("/api/folders/remove", dependencies=protected)
    async def remove_folder_post(body: FolderDeleteRequest) -> dict[str, object]:
        return await monitor.remove_folder(body.path)

    @router.post("/api/folders/pick", dependencies=protected)
    async def pick_folder() -> dict[str, object]:
        if not monitor.on_pick_folder:
            raise HTTPException(status_code=501, detail="Seletor nativo indisponível fora do modo desktop.")
        import asyncio

        selected = await asyncio.to_thread(monitor.on_pick_folder)
        if not selected:
            return {"cancelled": True, "state": monitor.get_snapshot()}
        try:
            snapshot = await monitor.add_folder(selected)
            return {"cancelled": False, "path": selected, "state": snapshot}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.put("/api/settings", dependencies=protected)
    async def update_settings(body: SettingsUpdateRequest) -> dict[str, object]:
        return await monitor.update_settings(body.model_dump(exclude_none=True))

    @router.post("/api/notifications/test", dependencies=protected)
    async def test_notification() -> dict[str, object]:
        return await monitor.action_test_notification()

    @router.post("/api/window/mode", dependencies=session_only)
    async def change_window_mode(body: WindowModeRequest) -> dict[str, str]:
        if monitor.on_window_mode:
            monitor.on_window_mode(body.mode, body.focus_repo_id)
        return {"mode": body.mode}

    @router.post("/api/account/login", dependencies=session_only)
    async def account_login(body: AccountLoginRequest) -> dict[str, object]:
        try:
            return await monitor.action_login_github(
                token=body.token,
                use_saved=body.use_saved,
                save_to_env=body.save_to_env,
            )
        except (AccountError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/account/logout", dependencies=session_only)
    async def account_logout(body: AccountLogoutRequest) -> dict[str, object]:
        return await monitor.action_logout_github(
            clear_gcm=body.clear_gcm,
            remove_saved_token=body.remove_saved_token,
        )

    @router.post("/api/account/remove-saved-token", dependencies=session_only)
    async def account_remove_saved_token() -> dict[str, object]:
        return await monitor.action_remove_saved_github_token()

    @router.get("/api/github/repos", dependencies=protected)
    async def github_list_repos(q: str | None = Query(default=None, max_length=120)) -> dict[str, object]:
        try:
            repos = await monitor.action_list_github_repos(query=q)
            return {"repos": repos}
        except AccountError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/github/pick-destination", dependencies=protected)
    async def github_pick_destination() -> dict[str, object]:
        if not monitor.on_pick_folder:
            raise HTTPException(status_code=501, detail="Seletor nativo indisponível fora do modo desktop.")
        import asyncio

        selected = await asyncio.to_thread(monitor.on_pick_folder)
        if not selected:
            return {"cancelled": True, "path": None}
        return {"cancelled": False, "path": selected}

    @router.post("/api/github/clone", dependencies=protected)
    async def github_clone(body: GithubCloneRequest) -> dict[str, object]:
        try:
            return await monitor.action_clone_github_repo(
                clone_url=body.clone_url,
                destination_dir=body.destination_dir,
                folder_name=body.folder_name,
                monitor_mode=body.monitor_mode,
            )
        except (GitError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.put("/api/ai/settings", dependencies=protected)
    async def update_ai_settings(body: AISettingsRequest) -> dict[str, object]:
        try:
            return await monitor.action_update_ai(body.model_dump(exclude_none=True))
        except AIError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/ai/models", dependencies=protected)
    async def list_ai_models(body: AIModelsRequest) -> dict[str, object]:
        return await monitor.action_list_ai_models(
            provider=body.provider,
            api_key=body.api_key,
            ollama_url=body.ollama_url,
        )

    @router.post("/api/repos/{repo_id}/generate-commit", dependencies=protected)
    async def repo_generate_commit(repo_id: str) -> dict[str, str]:
        try:
            message = await monitor.action_generate_commit_message(repo_id)
            return {"message": message}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (GitError, AIError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        token = websocket.query_params.get("token")
        if not verify_token_value(token):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        await ws_manager.connect(websocket)
        try:
            await websocket.send_json({"type": "state", "payload": monitor.get_snapshot()})
            while True:
                # Mantém a conexão aberta e aceita pings simples do frontend
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            await ws_manager.disconnect(websocket)
        except Exception:
            await ws_manager.disconnect(websocket)

    return router
