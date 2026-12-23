from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class FolderCreateRequest(BaseModel):
    path: str = Field(..., min_length=2, max_length=500)


class FolderDeleteRequest(BaseModel):
    path: str = Field(..., min_length=2, max_length=500)


class IgnoredRepoRestoreRequest(BaseModel):
    path: str = Field(..., min_length=2, max_length=500)

    @field_validator("path")
    @classmethod
    def reject_null_bytes(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "\x00" in cleaned:
            raise ValueError("Caminho inválido.")
        return cleaned


class CommitRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    stage_all: bool = True
    push_after: bool = False

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("A mensagem de commit não pode ficar vazia.")
        if "\x00" in cleaned:
            raise ValueError("A mensagem de commit contém caracteres inválidos.")
        return cleaned


class StageRequest(BaseModel):
    paths: list[str] = Field(default_factory=list, max_length=500)
    all: bool = False

    @field_validator("paths")
    @classmethod
    def validate_paths(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in values:
            if "\x00" in item or not item.strip():
                raise ValueError("Caminho de arquivo inválido.")
            cleaned.append(item.strip())
        return cleaned


class SettingsUpdateRequest(BaseModel):
    poll_interval_seconds: int | None = Field(default=None, ge=10, le=3600)
    notifications_enabled: bool | None = None
    notify_on_remote_commits: bool | None = None
    notify_on_local_changes: bool | None = None
    notify_on_errors: bool | None = None
    notify_on_sync_actions: bool | None = None
    notification_sound: Literal["default", "silent", "im", "mail", "reminder", "sms"] | None = None
    notification_duration: Literal["short", "long"] | None = None
    notification_show_icon: bool | None = None
    notification_group_summary: bool | None = None
    notification_max_per_cycle: int | None = Field(default=None, ge=1, le=10)
    notification_cooldown_seconds: int | None = Field(default=None, ge=15, le=600)
    in_app_toasts_enabled: bool | None = None
    auto_fetch_enabled: bool | None = None
    monitoring_paused: bool | None = None
    scan_depth: int | None = Field(default=None, ge=1, le=4)
    dock_position: Literal["above", "overlay"] | None = None
    taskbar_locked: bool | None = None


class WindowModeRequest(BaseModel):
    mode: Literal["panel", "taskbar", "tray"]
    focus_repo_id: str | None = Field(default=None, max_length=64)


class AccountLoginRequest(BaseModel):
    token: str | None = Field(default=None, max_length=300)
    use_saved: bool = False
    save_to_env: bool = True


class AccountLogoutRequest(BaseModel):
    clear_gcm: bool = False
    remove_saved_token: bool = False


class AISettingsRequest(BaseModel):
    provider: Literal["gemini", "groq", "openai", "ollama"] | None = None
    model: str | None = Field(default=None, min_length=1, max_length=120)
    language: Literal["pt-BR", "en"] | None = None
    ollama_url: str | None = Field(default=None, max_length=200)
    api_key: str | None = Field(default=None, max_length=400)
    remove_key: bool = False


class AIModelsRequest(BaseModel):
    provider: Literal["gemini", "groq", "openai", "ollama"]
    api_key: str | None = Field(default=None, max_length=400)
    ollama_url: str | None = Field(default=None, max_length=200)


class GithubCloneRequest(BaseModel):
    clone_url: str = Field(..., min_length=15, max_length=300)
    destination_dir: str = Field(..., min_length=2, max_length=500)
    folder_name: str | None = Field(default=None, min_length=1, max_length=120)
    monitor_mode: Literal["repo", "parent", "none"] = "repo"

    @field_validator("clone_url", "destination_dir")
    @classmethod
    def reject_null_bytes(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "\x00" in cleaned:
            raise ValueError("Valor contém caracteres inválidos.")
        return cleaned

    @field_validator("folder_name")
    @classmethod
    def validate_folder_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if "\x00" in cleaned or "/" in cleaned or "\\" in cleaned or cleaned in {".", ".."}:
            raise ValueError("Nome de pasta de destino inválido.")
        return cleaned


class PRMergeRequest(BaseModel):
    merge_method: Literal["merge", "squash", "rebase"] = "merge"
    commit_title: str | None = Field(default=None, max_length=200)
    sync_local: bool = True

    @field_validator("commit_title")
    @classmethod
    def validate_commit_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if "\x00" in cleaned:
            raise ValueError("Título do commit contém caracteres inválidos.")
        return cleaned

