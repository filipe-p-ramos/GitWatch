from __future__ import annotations

import hmac
import secrets
from typing import Iterable

from fastapi import Depends, HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

# Token efêmero gerado a cada execução do aplicativo desktop.
# Impede que sites abertos no navegador ou outros apps chamem o backend local.
SESSION_TOKEN: str = secrets.token_urlsafe(32)
TOKEN_HEADER_NAME: str = "X-GitWatch-Token"


def verify_token_value(candidate: str | None) -> bool:
    if not candidate:
        return False
    return hmac.compare_digest(candidate, SESSION_TOKEN)


async def require_session_token(request: Request) -> None:
    """Dependência FastAPI para proteger rotas sensíveis locais."""
    header_token = request.headers.get(TOKEN_HEADER_NAME)
    query_token = request.query_params.get("token")
    if verify_token_value(header_token) or verify_token_value(query_token):
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token de sessão local inválido ou ausente.",
    )


def sanitize_log_text(text: str, max_len: int = 500) -> str:
    """Previne Log Injection removendo quebras de linha e caracteres de controle."""
    cleaned = "".join(ch if ch.isprintable() and ch not in "\r\n\t" else " " for ch in str(text))
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def build_csp_header(port: int) -> str:
    origin = f"http://127.0.0.1:{port}"
    ws_origin = f"ws://127.0.0.1:{port}"
    return (
        "default-src 'self'; "
        f"connect-src 'self' {origin} {ws_origin}; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https://avatars.githubusercontent.com; "
        "font-src 'self' data:; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "object-src 'none';"
    )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Aplica cabeçalhos defensivos OWASP em todas as respostas HTTP."""

    def __init__(self, app, port: int = 0) -> None:
        super().__init__(app)
        self.port = port

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if self.port > 0:
            response.headers["Content-Security-Policy"] = build_csp_header(self.port)
        # Evita cache de respostas da API
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


def allowed_origins(port: int) -> list[str]:
    origins: list[str] = [f"http://127.0.0.1:{port}"]
    # Permite o servidor Vite em modo desenvolvimento caso ativo
    origins.extend(["http://127.0.0.1:5173", "http://localhost:5173"])
    return origins


def mask_sensitive_args(args: Iterable[str]) -> str:
    return " ".join(sanitize_log_text(a, max_len=120) for a in args)
