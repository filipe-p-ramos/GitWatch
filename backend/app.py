from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.core.config import APP_NAME, APP_VERSION, FRONTEND_DIST_DIR
from backend.core.security import SESSION_TOKEN, SecurityHeadersMiddleware, allowed_origins
from backend.routes.api import build_api_router
from backend.services.monitor_service import MonitorService
from backend.services.ws_manager import ConnectionManager


def create_app(port: int = 0) -> tuple[FastAPI, MonitorService, ConnectionManager]:
    ws_manager = ConnectionManager()
    monitor = MonitorService(ws_manager)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await monitor.start()
        try:
            yield
        finally:
            await monitor.stop()

    app = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware, port=port)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins(port),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-GitWatch-Token"],
    )

    app.include_router(build_api_router(monitor, ws_manager))

    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return HTMLResponse(content="Not Found", status_code=404)

        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        dist_root = FRONTEND_DIST_DIR.resolve()
        if full_path and candidate.is_file():
            try:
                candidate.relative_to(dist_root)
                return FileResponse(str(candidate))
            except ValueError:
                return HTMLResponse(content="Forbidden", status_code=403)

        index_file = FRONTEND_DIST_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse(
                content=(
                    "<html><body style='background:#181818;color:#eee;font-family:sans-serif;padding:24px'>"
                    "<h2>GitWatch</h2><p>Frontend ainda não compilado. Execute <code>npm run build</code> em <code>frontend/</code>.</p>"
                    "</body></html>"
                ),
                status_code=200,
            )
        html = index_file.read_text(encoding="utf-8")
        # Injeta apenas o token efêmero local desta execução na página servida pelo loopback
        injection = f'<script>window.__GITWATCH_TOKEN__="{SESSION_TOKEN}";</script>'
        if "</head>" in html:
            html = html.replace("</head>", f"{injection}</head>", 1)
        else:
            html = injection + html
        return HTMLResponse(content=html, headers={"Cache-Control": "no-store"})

    return app, monitor, ws_manager
