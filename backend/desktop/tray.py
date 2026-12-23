from __future__ import annotations

import threading
from typing import Callable

from PIL import Image, ImageDraw, ImageFont
import pystray


def create_tray_icon_image(behind_repos: int = 0, dirty_repos: int = 0, size: int = 64) -> Image.Image:
    """
    Desenha dinamicamente o ícone do GitWatch (bandeja, janela e arquivo .ico):
    - Fundo escuro com grafo Git azul/verde/roxo
    - Selo vermelho com número quando há repositórios com atualizações no GitHub
    - Ponto âmbar quando há apenas alterações locais pendentes
    """
    base = 256
    img = Image.new("RGBA", (base, base), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Base arredondada estilo dark IDE com borda azul vibrante
    draw.rounded_rectangle(
        (12, 12, 244, 244),
        radius=54,
        fill=(22, 24, 30, 255),
        outline=(55, 148, 255, 255),
        width=12,
    )

    # Grafo Git estilizado
    line_color = (55, 148, 255, 255) if behind_repos == 0 else (56, 189, 248, 255)
    draw.line((88, 66, 88, 190), fill=line_color, width=20)
    draw.line((88, 138, 168, 86), fill=line_color, width=16)
    draw.ellipse((58, 42, 118, 102), fill=(55, 148, 255, 255))
    draw.ellipse((58, 160, 118, 220), fill=(34, 197, 94, 255))
    draw.ellipse((138, 58, 198, 118), fill=(168, 85, 247, 255))

    # Badge de atualização remota (prioridade)
    if behind_repos > 0:
        draw.ellipse((142, 6, 250, 114), fill=(239, 68, 68, 255), outline=(22, 24, 30, 255), width=8)
        label = str(behind_repos) if behind_repos < 10 else "9+"
        try:
            font = ImageFont.truetype("arialbd.ttf", 64)
        except Exception:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((196 - tw / 2, 58 - th / 2 - 4), label, fill=(255, 255, 255, 255), font=font)
    elif dirty_repos > 0:
        draw.ellipse((166, 14, 242, 90), fill=(245, 158, 11, 255), outline=(22, 24, 30, 255), width=8)

    if size != base:
        return img.resize((size, size), Image.Resampling.LANCZOS)
    return img


def ensure_app_ico_file(target_path) -> str:
    """Gera o arquivo assets/gitwatch.ico multi-resolução para barra de tarefas e janela."""
    from pathlib import Path

    path = Path(target_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        master = create_tray_icon_image(0, 0, size=256)
        master.save(
            path,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    return str(path)


def ensure_toast_png_file(target_path) -> str:
    """Gera o arquivo assets/gitwatch_toast.png usado nas notificações Toast do Windows."""
    from pathlib import Path

    path = Path(target_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        img = create_tray_icon_image(0, 0, size=128)
        img.save(path, format="PNG")
    return str(path)


class TrayController:
    def __init__(
        self,
        on_open_panel: Callable[[], None],
        on_open_taskbar: Callable[[], None],
        on_fetch_all: Callable[[], None],
        on_pull_all: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_quit: Callable[[], None],
        is_paused: Callable[[], bool],
    ) -> None:
        self._on_open_panel = on_open_panel
        self._on_open_taskbar = on_open_taskbar
        self._on_fetch_all = on_fetch_all
        self._on_pull_all = on_pull_all
        self._on_toggle_pause = on_toggle_pause
        self._on_quit = on_quit
        self._is_paused = is_paused
        self._icon: pystray.Icon | None = None

    def start(self) -> None:
        menu = pystray.Menu(
            pystray.MenuItem("Abrir Painel", lambda icon, item: self._on_open_panel(), default=True),
            pystray.MenuItem("Modo Barra (Taskbar)", lambda icon, item: self._on_open_taskbar()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Atualizar Todos (Fetch)", lambda icon, item: self._on_fetch_all()),
            pystray.MenuItem("Baixar Todos (Pull)", lambda icon, item: self._on_pull_all()),
            pystray.MenuItem(
                lambda item: "Retomar Monitoramento" if self._is_paused() else "Pausar Monitoramento",
                lambda icon, item: self._on_toggle_pause(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", lambda icon, item: self._on_quit()),
        )
        self._icon = pystray.Icon(
            "GitWatch",
            create_tray_icon_image(0, 0),
            "GitWatch — Monitoramento Git",
            menu,
        )
        threading.Thread(target=self._icon.run, daemon=True, name="gitwatch-tray").start()

    def update_badge(self, behind_repos: int, dirty_repos: int) -> None:
        if not self._icon:
            return
        try:
            self._icon.icon = create_tray_icon_image(behind_repos, dirty_repos)
            if behind_repos > 0:
                self._icon.title = f"GitWatch — {behind_repos} projeto(s) com atualização no GitHub"
            elif dirty_repos > 0:
                self._icon.title = f"GitWatch — {dirty_repos} projeto(s) com alterações locais"
            else:
                self._icon.title = "GitWatch — Tudo sincronizado"
        except Exception:
            pass

    def stop(self) -> None:
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
