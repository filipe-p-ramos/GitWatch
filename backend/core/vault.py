from __future__ import annotations

import ctypes
import os
import threading
from ctypes import wintypes
from pathlib import Path

from backend.core.config import BASE_DIR

# - Credenciais de login (GitHub PAT): ficam EXCLUSIVAMENTE em memória RAM durante a sessão.
# - Chaves de API de IA: ficam salvas localmente em .env na raiz (ignorado pelo .gitignore,
#   nunca versionado nem enviado para o GitHub).
CRED_TYPE_GENERIC = 1
CRED_PREFIX = "GitWatch:"
ENV_PATH: Path = BASE_DIR / ".env"

_ram_lock = threading.Lock()
_env_lock = threading.Lock()
_ram_secrets: dict[str, str] = {}


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def purge_persisted_secrets() -> int:
    """
    Remove quaisquer credenciais legadas com prefixo 'GitWatch:*' do Windows Credential Manager
    para garantir que nenhuma senha/token de login fique presa na máquina.
    """
    removed = 0
    try:
        advapi32 = ctypes.windll.advapi32
        advapi32.CredEnumerateW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(ctypes.POINTER(ctypes.POINTER(_CREDENTIALW))),
        ]
        advapi32.CredEnumerateW.restype = wintypes.BOOL
        advapi32.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        advapi32.CredDeleteW.restype = wintypes.BOOL
        advapi32.CredFree.argtypes = [ctypes.c_void_p]

        count = wintypes.DWORD(0)
        pcreds = ctypes.POINTER(ctypes.POINTER(_CREDENTIALW))()
        if advapi32.CredEnumerateW(f"{CRED_PREFIX}*", 0, ctypes.byref(count), ctypes.byref(pcreds)):
            targets: list[str] = []
            try:
                for idx in range(int(count.value)):
                    cred = pcreds[idx].contents
                    if cred.TargetName:
                        targets.append(str(cred.TargetName))
            finally:
                advapi32.CredFree(pcreds)
            for target in targets:
                if advapi32.CredDeleteW(target, CRED_TYPE_GENERIC, 0):
                    removed += 1
    except Exception:
        pass
    return removed


def clear_all_secrets() -> None:
    """Limpa credenciais de sessão em memória RAM e quaisquer resquícios legados no Cofre Windows."""
    with _ram_lock:
        _ram_secrets.clear()
    purge_persisted_secrets()


def set_secret(key: str, secret: str, username: str = "gitwatch") -> bool:
    """Armazena um segredo de sessão exclusivamente em memória RAM."""
    if not secret:
        return delete_secret(key)
    with _ram_lock:
        _ram_secrets[key] = secret
    return True


def get_secret(key: str) -> str | None:
    """Recupera um segredo de sessão da memória RAM."""
    with _ram_lock:
        return _ram_secrets.get(key)


def delete_secret(key: str) -> bool:
    """Remove um segredo de sessão da memória RAM."""
    with _ram_lock:
        existed = key in _ram_secrets
        _ram_secrets.pop(key, None)
        return existed


def _read_env_lines_unlocked() -> list[str]:
    if not ENV_PATH.exists():
        return []
    try:
        return ENV_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def _write_env_lines_unlocked(lines: list[str]) -> None:
    tmp_path = ENV_PATH.with_suffix(".env.tmp")
    content = "\n".join(lines).rstrip() + "\n" if lines else ""
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, ENV_PATH)


def _parse_env_line(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return None
    key, raw_val = stripped.split("=", 1)
    key = key.strip()
    val = raw_val.strip()
    if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
        val = val[1:-1]
    return key, val


def get_env_secret(env_key: str, fallback_keys: tuple[str, ...] = ()) -> str | None:
    """Lê uma chave local do arquivo .env (ou variável de ambiente do processo)."""
    candidates = (env_key, *fallback_keys)
    with _env_lock:
        parsed: dict[str, str] = {}
        for line in _read_env_lines_unlocked():
            item = _parse_env_line(line)
            if item and item[1]:
                parsed[item[0]] = item[1]
    for name in candidates:
        if parsed.get(name):
            return parsed[name]
    for name in candidates:
        env_val = os.environ.get(name, "").strip()
        if env_val:
            return env_val
    return None


def set_env_secret(env_key: str, value: str) -> bool:
    """Grava/atualiza uma chave no arquivo local .env (ignorado pelo Git) de forma atômica."""
    cleaned = value.replace("\r", "").replace("\n", "").strip()
    if not cleaned:
        return delete_env_secret(env_key)
    try:
        with _env_lock:
            lines = _read_env_lines_unlocked()
            if not lines:
                lines = [
                    "# Arquivo local de chaves de IA do GitWatch (ignorado pelo .gitignore - nunca enviar ao GitHub)"
                ]
            updated: list[str] = []
            replaced = False
            for line in lines:
                item = _parse_env_line(line)
                if item and item[0] == env_key:
                    if not replaced:
                        updated.append(f'{env_key}="{cleaned}"')
                        replaced = True
                else:
                    updated.append(line)
            if not replaced:
                updated.append(f'{env_key}="{cleaned}"')
            _write_env_lines_unlocked(updated)
        return True
    except OSError:
        return False


def delete_env_secret(env_key: str) -> bool:
    """Remove uma chave do arquivo local .env."""
    try:
        with _env_lock:
            lines = _read_env_lines_unlocked()
            if not lines:
                return False
            kept: list[str] = []
            removed = False
            for line in lines:
                item = _parse_env_line(line)
                if item and item[0] == env_key:
                    removed = True
                else:
                    kept.append(line)
            if removed:
                _write_env_lines_unlocked(kept)
            return removed
    except OSError:
        return False


def mask_secret(secret: str | None) -> str | None:
    if not secret:
        return None
    if len(secret) <= 6:
        return "••••"
    return f"••••{secret[-4:]}"
