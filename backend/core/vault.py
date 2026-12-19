from __future__ import annotations

import ctypes
from ctypes import wintypes

# Acesso nativo ao Windows Credential Manager (advapi32.dll) — zero dependências extras.
# Os segredos ficam criptografados pelo próprio Windows para o usuário logado.
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
CRED_PREFIX = "GitWatch:"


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


def _target(key: str) -> str:
    return f"{CRED_PREFIX}{key}"


def set_secret(key: str, secret: str, username: str = "gitwatch") -> bool:
    """Armazena um segredo criptografado no Gerenciador de Credenciais do Windows."""
    if not secret:
        return delete_secret(key)
    try:
        advapi32 = ctypes.windll.advapi32
        blob = secret.encode("utf-16-le")
        buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)

        cred = _CREDENTIALW()
        cred.Flags = 0
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = _target(key)
        cred.Comment = "GitWatch Desktop Credential"
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        cred.AttributeCount = 0
        cred.Attributes = None
        cred.TargetAlias = None
        cred.UserName = username

        return bool(advapi32.CredWriteW(ctypes.byref(cred), 0))
    except Exception:
        return False


def get_secret(key: str) -> str | None:
    """Recupera um segredo do Gerenciador de Credenciais do Windows."""
    try:
        advapi32 = ctypes.windll.advapi32
        pcred = ctypes.POINTER(_CREDENTIALW)()
        advapi32.CredReadW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_CREDENTIALW)),
        ]
        advapi32.CredReadW.restype = wintypes.BOOL
        advapi32.CredFree.argtypes = [ctypes.c_void_p]

        ok = advapi32.CredReadW(_target(key), CRED_TYPE_GENERIC, 0, ctypes.byref(pcred))
        if not ok or not pcred:
            return None
        try:
            cred = pcred.contents
            size = int(cred.CredentialBlobSize)
            if size <= 0 or not cred.CredentialBlob:
                return None
            raw = ctypes.string_at(cred.CredentialBlob, size)
            return raw.decode("utf-16-le")
        finally:
            advapi32.CredFree(pcred)
    except Exception:
        return None


def delete_secret(key: str) -> bool:
    """Remove um segredo do Gerenciador de Credenciais do Windows."""
    try:
        advapi32 = ctypes.windll.advapi32
        advapi32.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        advapi32.CredDeleteW.restype = wintypes.BOOL
        return bool(advapi32.CredDeleteW(_target(key), CRED_TYPE_GENERIC, 0))
    except Exception:
        return False


def mask_secret(secret: str | None) -> str | None:
    if not secret:
        return None
    if len(secret) <= 6:
        return "••••"
    return f"••••{secret[-4:]}"
