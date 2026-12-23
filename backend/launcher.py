from __future__ import annotations

import asyncio
import os
import socket
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
import webview

# Garante que a raiz do projeto esteja no sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Sob pythonw.exe (sem console), sys.stdout/stderr são None; redireciona para devnull
# para evitar exceções em bibliotecas que chamam .isatty()/.write().
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from backend.app import create_app
from backend.core.audit import log_event
from backend.core.config import APP_NAME, ASSETS_DIR, load_config, save_config
from backend.core.vault import clear_all_secrets
from backend.desktop.notifications import send_windows_toast
from backend.desktop.tray import TrayController, ensure_app_ico_file, ensure_toast_png_file
from backend.services.account_service import is_authenticated
from backend.desktop.win32_utils import (
    acquire_single_instance,
    apply_window_icon,
    clamp_rect_to_screen,
    compute_panel_position,
    compute_taskbar_position,
    enable_dpi_awareness,
    focus_existing_window,
    get_cursor_pos,
    get_window_rect_by_title,
    is_left_mouse_down,
    set_app_user_model_id,
    set_window_bounds_topmost,
    set_window_topmost,
)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_server(port: int, timeout: float = 8.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except OSError:
            time.sleep(0.08)
    return False


class GitWatchDesktop:
    def __init__(self) -> None:
        self.port = _find_free_port()
        self.app, self.monitor, self.ws = create_app(port=self.port)
        self.server: uvicorn.Server | None = None
        self.server_loop: asyncio.AbstractEventLoop | None = None
        self.window: webview.Window | None = None
        self.tray: TrayController | None = None
        self._current_mode: str = "panel"
        self._quitting = False
        self._interacting = False
        self._saved_panel_size: tuple[int, int] = (465, 820)
        self._saved_taskbar_size: tuple[int, int] = (380, 38)
        self._load_saved_sizes()

        self._toast_icon_path: str = str(ASSETS_DIR / "gitwatch_toast.png")

        # Liga callbacks entre MonitorService e camada desktop
        self.monitor.on_notify = self._handle_notify
        self.monitor.on_badge_change = self._handle_badge_change
        self.monitor.on_window_mode = self._handle_window_mode
        self.monitor.on_pick_folder = self._pick_folder_dialog

    def _load_saved_sizes(self) -> None:
        cfg = load_config()
        pb = cfg.get("panel_bounds", {})
        tb = cfg.get("taskbar_bounds", {})
        self._saved_panel_size = (int(pb.get("width") or 465), int(pb.get("height") or 820))
        self._saved_taskbar_size = (int(tb.get("width") or 420), int(tb.get("height") or 38))
        self._taskbar_locked_pos: tuple[int, int] | None = None
        if cfg.get("taskbar_locked") and tb.get("x") is not None and tb.get("y") is not None:
            self._taskbar_locked_pos = (int(tb["x"]), int(tb["y"]))

    def _run_server(self) -> None:
        config = uvicorn.Config(
            self.app,
            host="127.0.0.1",
            port=self.port,
            log_level="warning",
            log_config=None,
            access_log=False,
            ws="auto",
        )
        self.server = uvicorn.Server(config)
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.server_loop = loop
        try:
            loop.run_until_complete(self.server.serve())
        finally:
            loop.close()

    def _run_coro(self, coro) -> None:
        if self.server_loop and self.server_loop.is_running():
            asyncio.run_coroutine_threadsafe(coro, self.server_loop)

    def _handle_notify(
        self,
        title: str,
        body: str,
        repo_id: str | None,
        options: dict | None = None,
    ) -> None:
        opts = options or {}
        send_windows_toast(
            title,
            body,
            sound=str(opts.get("sound", "default")),
            duration=str(opts.get("duration", "short")),
            show_icon=bool(opts.get("show_icon", True)),
            icon_path=self._toast_icon_path,
            tag=opts.get("tag") or repo_id,
        )

    def _handle_badge_change(self, behind_repos: int, dirty_repos: int) -> None:
        if self.tray:
            self.tray.update_badge(behind_repos, dirty_repos)

    def _pick_folder_dialog(self) -> str | None:
        if not self.window:
            return None
        try:
            result = self.window.create_file_dialog(webview.FileDialog.FOLDER)
            if result and len(result) > 0:
                return str(result[0])
        except Exception:
            try:
                result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
                if result and len(result) > 0:
                    return str(result[0])
            except Exception as exc:
                log_event("WARN", "PICK_FOLDER", f"Erro ao abrir seletor de pasta: {exc}")
        return None

    def _persist_mode(self, mode: str) -> None:
        cfg = self.monitor.config
        cfg["window_mode"] = mode
        save_config(cfg)

    def _notify_frontend_mode(self, mode: str, focus_repo_id: str | None = None) -> None:
        self._run_coro(
            self.ws.broadcast("window_mode", {"mode": mode, "focus_repo_id": focus_repo_id})
        )

    def _save_taskbar_rect(self, x: int, y: int, w: int, h: int) -> None:
        self._saved_taskbar_size = (w, h)
        if self.monitor.config.get("taskbar_locked"):
            self._taskbar_locked_pos = (x, y)
        cfg = self.monitor.config
        cfg["taskbar_bounds"] = {"x": x, "y": y, "width": w, "height": h}
        save_config(cfg)

    def _current_window_center(self) -> tuple[int, int] | None:
        rect = get_window_rect_by_title(APP_NAME)
        if not rect:
            return None
        rx, ry, rw, rh = rect
        return rx + rw // 2, ry + rh // 2

    def _start_interactive_drag(self) -> None:
        """
        Arraste nativo suave (~80fps) lendo cursor Win32 em múltiplos monitores:
        - No modo 'taskbar': respeita o cadeado (taskbar_locked) e mantém topmost.
        - No modo 'panel' (expandido): NUNCA fica travado e permite mover entre qualquer monitor.
        """
        is_panel = self._current_mode == "panel"
        if self._interacting:
            return
        if not is_panel and bool(self.monitor.config.get("taskbar_locked", False)):
            return
        rect = get_window_rect_by_title(APP_NAME)
        if not rect:
            return
        start_x, start_y, w, h = rect
        cx0, cy0 = get_cursor_pos()
        self._interacting = True

        def _loop() -> None:
            last_x, last_y = start_x, start_y
            try:
                while not self._quitting and is_left_mouse_down():
                    cx, cy = get_cursor_pos()
                    nx, ny, nw, nh = clamp_rect_to_screen(
                        start_x + (cx - cx0),
                        start_y + (cy - cy0),
                        w,
                        h,
                        allow_straddle=True,
                    )
                    if nx != last_x or ny != last_y:
                        # Passa w=None, h=None (SWP_NOSIZE) salvo se monitor destino for menor que a janela
                        set_window_bounds_topmost(
                            APP_NAME,
                            nx,
                            ny,
                            nw if nw != w else None,
                            nh if nh != h else None,
                            topmost=(not is_panel),
                        )
                        last_x, last_y = nx, ny
                    time.sleep(0.012)
                final_rect = get_window_rect_by_title(APP_NAME) or (last_x, last_y, w, h)
                fx, fy, fw, fh = final_rect
                if is_panel:
                    cfg = self.monitor.config
                    cfg["panel_bounds"] = {"x": fx, "y": fy, "width": fw, "height": fh}
                    save_config(cfg)
                else:
                    self._save_taskbar_rect(fx, fy, fw, fh)
            finally:
                self._interacting = False

        threading.Thread(target=_loop, daemon=True, name="gitwatch-drag").start()

    def _start_interactive_resize(self, edge: str) -> None:
        """Redimensionamento horizontal suave pela borda esquerda ou direita da barra."""
        if self._interacting or edge not in {"left", "right"}:
            return
        rect = get_window_rect_by_title(APP_NAME)
        if not rect:
            return
        start_x, start_y, start_w, start_h = rect
        start_right = start_x + start_w
        cx0, _ = get_cursor_pos()
        min_w = 260
        max_w = 1400
        self._interacting = True

        def _loop() -> None:
            last_x, last_w = start_x, start_w
            try:
                while not self._quitting and is_left_mouse_down():
                    cx, _ = get_cursor_pos()
                    dx = cx - cx0
                    if edge == "right":
                        nw = max(min_w, min(max_w, start_w + dx))
                        nx = start_x
                    else:
                        nw = max(min_w, min(max_w, start_w - dx))
                        nx = start_right - nw
                    nx, ny, nw, nh = clamp_rect_to_screen(nx, start_y, nw, start_h, allow_straddle=False)
                    if nx != last_x or nw != last_w:
                        set_window_bounds_topmost(APP_NAME, nx, ny, nw, nh, topmost=True)
                        last_x, last_w = nx, nw
                    time.sleep(0.012)
                self._save_taskbar_rect(last_x, start_y, last_w, start_h)
            finally:
                self._interacting = False

        threading.Thread(target=_loop, daemon=True, name="gitwatch-resize").start()

    def _snap_taskbar_to_tray(self) -> None:
        """Encaixa a barra exatamente na taskbar do monitor onde a janela se encontra."""
        repo_count = max(1, len(self.monitor._repo_registry))
        logical_w = min(410, max(300, 120 + repo_count * 64))
        logical_h = 38
        dock_pos = self.monitor.config.get("dock_position", "overlay")
        anchor = self._current_window_center()
        x, y, w, h = compute_taskbar_position(logical_w, logical_h, mode=dock_pos, anchor_point=anchor)
        self._save_taskbar_rect(x, y, w, h)
        try:
            self.window.show()
            self.window.restore()
            self.window.on_top = True
            set_window_bounds_topmost(APP_NAME, x, y, w, h, topmost=True)
        except Exception:
            pass

    def _toggle_taskbar_lock(self, locked: bool | None = None) -> bool:
        """Trava ou destrava a posição exata atual do widget sobre a barra de tarefas."""
        cfg = self.monitor.config
        target = (not bool(cfg.get("taskbar_locked", False))) if locked is None else bool(locked)
        cfg["taskbar_locked"] = target
        if target:
            rect = get_window_rect_by_title(APP_NAME)
            if rect:
                x, y, w, h = rect
                self._taskbar_locked_pos = (x, y)
                self._saved_taskbar_size = (w, h)
                cfg["taskbar_bounds"] = {"x": x, "y": y, "width": w, "height": h}
        else:
            self._taskbar_locked_pos = None
        save_config(cfg)
        self._run_coro(self.monitor.broadcast_state())
        return target

    def _topmost_keeper_loop(self) -> None:
        """
        No Windows 11, clicar na barra de tarefas pode jogar janelas comuns para trás dela.
        Este loop ultra-leve mantém o widget sempre acima da barra (igual Task Bar Hero)
        sem roubar foco de teclado (SWP_NOACTIVATE).
        """
        while not self._quitting:
            if self._current_mode == "taskbar" and self.window and not self._interacting:
                locked = bool(self.monitor.config.get("taskbar_locked", False))
                if locked and self._taskbar_locked_pos:
                    lx, ly = self._taskbar_locked_pos
                    lw, lh = self._saved_taskbar_size
                    set_window_bounds_topmost(APP_NAME, lx, ly, lw, lh, topmost=True)
                else:
                    set_window_bounds_topmost(APP_NAME, None, None, None, None, topmost=True)
            time.sleep(0.35)

    def _handle_window_mode(self, mode: str, focus_repo_id: str | None = None) -> None:
        if not self.window:
            return
        if mode == "taskbar" and not is_authenticated():
            mode = "panel"
        if mode == "tray":
            self._current_mode = "tray"
            try:
                self.window.hide()
            except Exception:
                pass
            return

        if mode == "taskbar":
            tb = self.monitor.config.get("taskbar_bounds", {})
            repo_count = max(1, len(self.monitor._repo_registry))
            logical_w = min(410, max(300, 120 + repo_count * 64))
            logical_h = 38
            dock_pos = self.monitor.config.get("dock_position", "overlay")
            if tb.get("x") is not None and tb.get("y") is not None:
                x, y, w, h = clamp_rect_to_screen(
                    int(tb["x"]),
                    int(tb["y"]),
                    int(tb.get("width") or 460),
                    int(tb.get("height") or 46),
                    allow_straddle=False,
                )
                self._taskbar_locked_pos = (x, y) if self.monitor.config.get("taskbar_locked") else None
            else:
                anchor = self._current_window_center()
                x, y, w, h = compute_taskbar_position(
                    logical_w,
                    logical_h,
                    mode=dock_pos,
                    anchor_point=anchor,
                )
                self._taskbar_locked_pos = None
            self._saved_taskbar_size = (w, h)
            self._current_mode = "taskbar"
            self._persist_mode("taskbar")
            try:
                self.window.show()
                self.window.restore()
                self.window.on_top = True
                # Posicionamento puro via Win32 SetWindowPos (zero double-scaling DPI!)
                set_window_bounds_topmost(APP_NAME, x, y, w, h, topmost=True)
                time.sleep(0.06)
                set_window_bounds_topmost(APP_NAME, x, y, w, h, topmost=True)
            except Exception:
                pass
            self._notify_frontend_mode("taskbar", focus_repo_id)
            return

        # Modo painel completo (restaura monitor e posição salvos ou usa monitor atual)
        pb = self.monitor.config.get("panel_bounds", {})
        if pb.get("x") is not None and pb.get("y") is not None:
            x, y, w, h = clamp_rect_to_screen(
                int(pb["x"]),
                int(pb["y"]),
                int(pb.get("width") or self._saved_panel_size[0] or 465),
                int(pb.get("height") or self._saved_panel_size[1] or 820),
                allow_straddle=False,
            )
        else:
            anchor = self._current_window_center()
            x, y, w, h = compute_panel_position(465, 820, anchor_point=anchor)
        self._current_mode = "panel"
        self._persist_mode("panel")
        try:
            self.window.show()
            self.window.restore()
            self.window.on_top = False
            set_window_bounds_topmost(APP_NAME, x, y, w, h, topmost=False)
            time.sleep(0.06)
            set_window_bounds_topmost(APP_NAME, x, y, w, h, topmost=False)
        except Exception:
            pass
        self._notify_frontend_mode("panel", focus_repo_id)

    def _on_closing(self) -> bool:
        if self._quitting:
            return True
        # Fechamento real (Alt+F4, barra de tarefas ou botão X). Para ir ao relógio, usar hide_to_tray().
        self._quitting = True
        clear_all_secrets()
        log_event("INFO", "EXIT", "GitWatch encerrado pelo usuário (sessão e credenciais limpas).")
        if self.tray:
            self.tray.stop()
        if self.server:
            self.server.should_exit = True
        return True

    def _quit_app(self) -> None:
        self._quitting = True
        clear_all_secrets()
        log_event("INFO", "EXIT", "GitWatch encerrado pelo usuário (sessão e credenciais limpas).")
        if self.tray:
            self.tray.stop()
        if self.server:
            self.server.should_exit = True
        if self.window:
            try:
                self.window.destroy()
            except Exception:
                pass
        os._exit(0)

    def _make_js_api(self):
        desktop = self

        class DesktopAPI:
            def set_mode(self, mode: str, focus_repo_id: str | None = None) -> None:
                desktop._handle_window_mode(mode, focus_repo_id)

            def snap_taskbar(self) -> None:
                desktop._snap_taskbar_to_tray()

            def begin_drag(self) -> None:
                desktop._start_interactive_drag()

            def begin_resize(self, edge: str) -> None:
                desktop._start_interactive_resize(edge)

            def toggle_taskbar_lock(self, locked: bool | None = None) -> bool:
                return desktop._toggle_taskbar_lock(locked)

            def minimize_window(self) -> None:
                if desktop.window:
                    desktop.window.minimize()

            def hide_to_tray(self) -> None:
                if desktop.window:
                    desktop.window.hide()

            def quit_app(self) -> None:
                desktop._quit_app()

            def open_repo_folder(self, repo_id: str) -> bool:
                try:
                    rpath, _ = desktop.monitor.resolve_repo(repo_id)
                    if rpath.exists():
                        os.startfile(str(rpath))
                        return True
                except Exception:
                    pass
                return False

            def open_repo_remote(self, repo_id: str) -> bool:
                try:
                    state = desktop.monitor._repo_states.get(repo_id, {})
                    raw = state.get("remote_url") or ""
                    url = _remote_to_https_url(raw)
                    if url:
                        import webbrowser

                        webbrowser.open(url)
                        return True
                except Exception:
                    pass
                return False

            def open_github_token_page(self) -> bool:
                try:
                    import webbrowser

                    webbrowser.open(
                        "https://github.com/settings/tokens/new?scopes=repo,read:user&description=GitWatch"
                    )
                    return True
                except Exception:
                    return False

            def open_windows_notification_settings(self) -> bool:
                """Abre a página nativa de notificações do Windows (URI constante, sem input externo)."""
                try:
                    os.startfile("ms-settings:notifications")
                    return True
                except Exception:
                    return False

            def open_external_url(self, raw_url: str) -> bool:
                """Abre apenas URLs oficiais de provedores permitidos (previne Arbitrary URL Launch)."""
                allowed_hosts = {
                    "aistudio.google.com",
                    "console.groq.com",
                    "platform.openai.com",
                    "ollama.com",
                    "github.com",
                    "www.ramoslab.tec.br",
                    "ramoslab.tec.br",
                }
                try:
                    parsed = urlparse(str(raw_url).strip())
                    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in allowed_hosts:
                        return False
                    import webbrowser

                    webbrowser.open(parsed.geturl())
                    return True
                except Exception:
                    return False

        return DesktopAPI()

    def run(self) -> None:
        # Ativa DPI Awareness + identidade própria antes de criar janela (evita double-scaling e ícone do Python)
        enable_dpi_awareness()
        set_app_user_model_id("GitWatch.Desktop.App.1")
        ico_path = ensure_app_ico_file(ASSETS_DIR / "gitwatch.ico")
        self._toast_icon_path = ensure_toast_png_file(ASSETS_DIR / "gitwatch_toast.png")

        if not acquire_single_instance():
            focus_existing_window(APP_NAME)
            send_windows_toast(APP_NAME, "O GitWatch já está aberto e foi trazido para a tela.")
            return

        log_event("INFO", "BOOT", f"Iniciando {APP_NAME} na porta local {self.port}...")
        server_thread = threading.Thread(target=self._run_server, daemon=True, name="gitwatch-server")
        server_thread.start()
        if not _wait_for_server(self.port):
            log_event("ERROR", "BOOT", "Backend local não respondeu dentro do tempo limite.")
            return

        self.tray = TrayController(
            on_open_panel=lambda: self._handle_window_mode("panel"),
            on_open_taskbar=lambda: self._handle_window_mode("taskbar"),
            on_fetch_all=lambda: self._run_coro(self.monitor.fetch_all()),
            on_pull_all=lambda: self._run_coro(self.monitor.pull_all()),
            on_toggle_pause=lambda: self._run_coro(
                self.monitor.update_settings(
                    {"monitoring_paused": not bool(self.monitor.config.get("monitoring_paused", False))}
                )
            ),
            on_quit=self._quit_app,
            is_paused=lambda: bool(self.monitor.config.get("monitoring_paused", False)),
        )
        self.tray.start()

        lw, lh = 465, 820
        px, py, pw, ph = compute_panel_position(lw, lh)
        self.window = webview.create_window(
            title=APP_NAME,
            url=f"http://127.0.0.1:{self.port}/",
            width=lw,
            height=lh,
            min_size=(260, 34),
            resizable=True,
            frameless=True,
            easy_drag=False,
            on_top=False,
            background_color="#181818",
            js_api=self._make_js_api(),
        )
        self.window.events.closing += self._on_closing

        # Limpa quaisquer credenciais legadas no início para garantir arranque 100% deslogado
        clear_all_secrets()

        # Mantém cache apenas em memória (private_mode=True) para não prender cookies/credenciais em disco
        def _after_window_ready() -> None:
            for _ in range(25):
                if get_window_rect_by_title(APP_NAME):
                    break
                time.sleep(0.15)
            # Restaura monitor/posição salvos do painel ou posiciona no monitor principal
            pb = self.monitor.config.get("panel_bounds", {})
            if pb.get("x") is not None and pb.get("y") is not None:
                fx, fy, fw, fh = clamp_rect_to_screen(
                    int(pb["x"]),
                    int(pb["y"]),
                    int(pb.get("width") or lw),
                    int(pb.get("height") or lh),
                    allow_straddle=False,
                )
            else:
                fx, fy, fw, fh = compute_panel_position(lw, lh)
            set_window_bounds_topmost(APP_NAME, fx, fy, fw, fh, topmost=False)
            for _ in range(4):
                apply_window_icon(APP_NAME, ico_path)
                time.sleep(0.25)
            self._topmost_keeper_loop()

        threading.Thread(target=_after_window_ready, daemon=True, name="gitwatch-icon").start()
        webview.start(
            gui="edgechromium",
            private_mode=True,
            icon=ico_path,
        )
        self._quit_app()


def _remote_to_https_url(raw: str) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if cleaned.startswith("git@github.com:"):
        repo_part = cleaned[len("git@github.com:") :].removesuffix(".git")
        return f"https://github.com/{repo_part}"
    parsed = urlparse(cleaned)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return cleaned.removesuffix(".git")
    return None


if __name__ == "__main__":
    try:
        GitWatchDesktop().run()
    except Exception:
        import traceback

        crash_dir = ROOT_DIR / "logs"
        crash_dir.mkdir(parents=True, exist_ok=True)
        crash_file = crash_dir / "crash.log"
        crash_text = traceback.format_exc()
        try:
            with crash_file.open("a", encoding="utf-8") as fh:
                fh.write(crash_text + "\n---\n")
        except OSError:
            pass
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0,
                f"Erro ao iniciar o GitWatch.\nDetalhes gravados em:\n{crash_file}",
                "GitWatch - Erro de Inicializacao",
                0x10,
            )
        except Exception:
            pass
