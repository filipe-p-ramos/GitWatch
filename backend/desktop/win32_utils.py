from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Any

# Constantes Win32
SPI_GETWORKAREA = 0x0030
ERROR_ALREADY_EXISTS = 183
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
SWP_NOACTIVATE = 0x0010

MONITOR_DEFAULTTONEAREST = 2
MONITORINFOF_PRIMARY = 1
MDT_EFFECTIVE_DPI = 0

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
    ]


_user32 = ctypes.windll.user32
_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowExW.restype = wintypes.HWND
_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
_user32.GetWindowRect.restype = wintypes.BOOL
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.ShowWindow.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
_user32.SetWindowPos.restype = wintypes.BOOL
_user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE,
    wintypes.LPCWSTR,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
_user32.LoadImageW.restype = wintypes.HANDLE
_user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.SendMessageW.restype = ctypes.c_ssize_t
_user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL
_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short
_user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
_user32.MonitorFromPoint.restype = wintypes.HMONITOR
_user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
_user32.GetMonitorInfoW.restype = wintypes.BOOL

_MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(RECT),
    wintypes.LPARAM,
)
_user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(RECT), _MONITORENUMPROC, wintypes.LPARAM]
_user32.EnumDisplayMonitors.restype = wintypes.BOOL

_mutex_handle = None


def acquire_single_instance(name: str = "Local\\GitWatchDesktopMutex_v1") -> bool:
    """Garante que apenas uma instância do GitWatch rode por vez."""
    global _mutex_handle
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, name)
        if not handle:
            return True
        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        _mutex_handle = handle
        return True
    except Exception:
        return True


def _get_monitor_scale(hmon: int) -> float:
    try:
        dpi_x = wintypes.UINT(96)
        dpi_y = wintypes.UINT(96)
        res = ctypes.windll.shcore.GetDpiForMonitor(
            hmon, MDT_EFFECTIVE_DPI, ctypes.byref(dpi_x), ctypes.byref(dpi_y)
        )
        if res == 0 and dpi_x.value > 0:
            return max(1.0, float(dpi_x.value) / 96.0)
    except Exception:
        pass
    try:
        dpi = _user32.GetDpiForSystem()
        return max(1.0, float(dpi) / 96.0)
    except Exception:
        return 1.0


def _read_monitor_info(hmon: int) -> dict[str, Any] | None:
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return None
    m = mi.rcMonitor
    w = mi.rcWork
    return {
        "hmon": int(hmon),
        "mon_left": int(m.left),
        "mon_top": int(m.top),
        "mon_right": int(m.right),
        "mon_bottom": int(m.bottom),
        "mon_w": max(1, int(m.right - m.left)),
        "mon_h": max(1, int(m.bottom - m.top)),
        "work_left": int(w.left),
        "work_top": int(w.top),
        "work_right": int(w.right),
        "work_bottom": int(w.bottom),
        "is_primary": bool(mi.dwFlags & MONITORINFOF_PRIMARY),
        "scale": _get_monitor_scale(hmon),
    }


def _primary_fallback_monitor() -> dict[str, Any]:
    screen_w = max(800, int(_user32.GetSystemMetrics(0)))
    screen_h = max(600, int(_user32.GetSystemMetrics(1)))
    work = RECT()
    _user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0)
    try:
        dpi = _user32.GetDpiForSystem()
        scale = max(1.0, float(dpi) / 96.0)
    except Exception:
        scale = 1.0
    return {
        "hmon": 0,
        "mon_left": 0,
        "mon_top": 0,
        "mon_right": screen_w,
        "mon_bottom": screen_h,
        "mon_w": screen_w,
        "mon_h": screen_h,
        "work_left": int(work.left),
        "work_top": int(work.top),
        "work_right": int(work.right),
        "work_bottom": int(work.bottom),
        "is_primary": True,
        "scale": scale,
    }


def get_all_monitors() -> list[dict[str, Any]]:
    """Lista todos os monitores conectados em pixels físicos (suporte multi-monitor completo)."""
    monitors: list[dict[str, Any]] = []

    def _cb(hmon, _hdc, _lprc, _data) -> bool:
        info = _read_monitor_info(hmon)
        if info:
            monitors.append(info)
        return True

    try:
        _user32.EnumDisplayMonitors(None, None, _MONITORENUMPROC(_cb), 0)
    except Exception:
        pass
    return monitors or [_primary_fallback_monitor()]


def get_monitor_at_point(x: int, y: int) -> dict[str, Any]:
    """Retorna as métricas físicas e DPI do monitor mais próximo ao ponto (x, y)."""
    try:
        hmon = _user32.MonitorFromPoint(POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST)
        if hmon:
            info = _read_monitor_info(hmon)
            if info:
                return info
    except Exception:
        pass
    return get_all_monitors()[0]


def get_work_area_and_taskbar(anchor_point: tuple[int, int] | None = None) -> dict[str, Any]:
    """Retorna dimensões da área útil, da barra de tarefas e da bandeja para o monitor alvo."""
    if anchor_point:
        mon = get_monitor_at_point(anchor_point[0], anchor_point[1])
    else:
        mons = get_all_monitors()
        mon = next((m for m in mons if m["is_primary"]), mons[0])

    tb_left = mon["mon_left"]
    tb_right = mon["mon_right"]
    tb_top = mon["work_bottom"]
    tb_bottom = mon["mon_bottom"]
    tb_height = max(0, tb_bottom - tb_top)
    tray_left = tb_right - int(round(220 * mon["scale"]))

    if mon["is_primary"]:
        taskbar_hwnd = _user32.FindWindowW("Shell_TrayWnd", None)
        tb_rect = RECT()
        if taskbar_hwnd and _user32.GetWindowRect(taskbar_hwnd, ctypes.byref(tb_rect)):
            tb_left = int(tb_rect.left)
            tb_top = int(tb_rect.top)
            tb_right = int(tb_rect.right)
            tb_bottom = int(tb_rect.bottom)
            tb_height = max(0, tb_bottom - tb_top)

            tray_hwnd = _user32.FindWindowExW(taskbar_hwnd, 0, "TrayNotifyWnd", None)
            tr = RECT()
            if tray_hwnd and _user32.GetWindowRect(tray_hwnd, ctypes.byref(tr)):
                if tr.left > tb_left + 100:
                    tray_left = int(tr.left)
    else:
        # Procura barra de tarefas secundária (Shell_SecondaryTrayWnd) pertencente a este monitor
        prev = None
        while True:
            sec_hwnd = _user32.FindWindowExW(None, prev, "Shell_SecondaryTrayWnd", None)
            if not sec_hwnd:
                break
            prev = sec_hwnd
            sr = RECT()
            if _user32.GetWindowRect(sec_hwnd, ctypes.byref(sr)):
                cx = (sr.left + sr.right) // 2
                cy = (sr.top + sr.bottom) // 2
                if (
                    mon["mon_left"] <= cx <= mon["mon_right"]
                    and mon["mon_top"] <= cy <= mon["mon_bottom"]
                ):
                    tb_left = int(sr.left)
                    tb_top = int(sr.top)
                    tb_right = int(sr.right)
                    tb_bottom = int(sr.bottom)
                    tb_height = max(0, tb_bottom - tb_top)
                    tray_left = tb_right - int(round(160 * mon["scale"]))
                    break

    return {
        **mon,
        "screen_w": mon["mon_w"],
        "screen_h": mon["mon_h"],
        "tb_left": tb_left,
        "tb_top": tb_top,
        "tb_right": tb_right,
        "tb_bottom": tb_bottom,
        "tb_height": tb_height,
        "tray_left": tray_left,
    }


def compute_taskbar_position(
    width: int,
    height: int,
    mode: str = "overlay",
    anchor_point: tuple[int, int] | None = None,
) -> tuple[int, int, int, int]:
    """
    Calcula (x, y, w_px, h_px) em pixels FÍSICOS (compatível com SetWindowPos)
    para o monitor especificado por anchor_point (ou monitor principal).
    """
    info = get_work_area_and_taskbar(anchor_point=anchor_point)
    scale = info["scale"]
    w_px = int(round(width * scale))
    h_px = int(round(height * scale))
    if mode == "overlay":
        if info["tb_height"] >= 32:
            h_px = min(h_px, max(28, info["tb_height"] - int(round(10 * scale))))
            y = info["tb_top"] + max(0, (info["tb_height"] - h_px) // 2)
        else:
            y = max(info["work_top"] + 8, info["work_bottom"] - h_px - 4)
        x = max(info["tb_left"] + 8, info["tray_left"] - w_px - int(round(6 * scale)))
        x = min(x, info["tb_right"] - w_px - 4)
        y = min(max(y, info["tb_top"]), info["mon_bottom"] - h_px)
        return int(x), int(y), int(w_px), int(h_px)

    x = max(info["work_left"] + 8, info["work_right"] - w_px - int(round(12 * scale)))
    y = max(info["work_top"] + 8, info["work_bottom"] - h_px - int(round(4 * scale)))
    return int(x), int(y), int(w_px), int(h_px)


def clamp_rect_to_screen(
    x: int,
    y: int,
    w: int,
    h: int,
    allow_straddle: bool = False,
) -> tuple[int, int, int, int]:
    """
    Limita coordenadas de janela respeitando TODOS os monitores conectados.
    - allow_straddle=True: durante o arraste, permite atravessar livremente entre monitores
      adjacentes (inclusive coordenadas negativas ou > largura do monitor principal), impedindo
      apenas que a janela saia para fora da área visível de todos os monitores.
    - allow_straddle=False: ao restaurar posição salva, encaixa com segurança dentro do
      monitor mais próximo.
    """
    x, y, w, h = int(x), int(y), int(w), int(h)
    monitors = get_all_monitors()
    cx = x + w // 2
    cy = y + h // 2
    mon = get_monitor_at_point(cx, cy)

    w = min(max(240, w), max(240, mon["mon_w"] - 8))
    h = min(max(28, h), max(28, mon["mon_h"] - 8))

    if not allow_straddle:
        x = min(max(mon["mon_left"], x), mon["mon_right"] - w)
        y = min(max(mon["mon_top"], y), mon["mon_bottom"] - h)
        return x, y, w, h

    # Verifica se há monitores adjacentes em cada direção (mesmo com alturas/offsets diferentes)
    has_left = any(m["mon_right"] <= mon["mon_left"] + 4 for m in monitors)
    has_right = any(m["mon_left"] >= mon["mon_right"] - 4 for m in monitors)
    has_top = any(m["mon_bottom"] <= mon["mon_top"] + 4 for m in monitors)
    has_bottom = any(m["mon_top"] >= mon["mon_bottom"] - 4 for m in monitors)

    if not has_left:
        x = max(mon["mon_left"], x)
    if not has_right:
        x = min(mon["mon_right"] - w, x)
    if not has_top:
        y = max(mon["mon_top"], y)
    if not has_bottom:
        y = min(mon["mon_bottom"] - h, y)

    return x, y, w, h


def focus_existing_window(title: str) -> bool:
    """Restaura e traz para frente uma janela GitWatch já em execução (inclusive se oculta na bandeja)."""
    try:
        hwnd = _user32.FindWindowW(None, title)
        if not hwnd:
            return False
        SW_SHOW = 5
        SW_RESTORE = 9
        _user32.ShowWindow(hwnd, SW_SHOW)
        _user32.ShowWindow(hwnd, SW_RESTORE)
        _user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def get_window_rect_by_title(title: str) -> tuple[int, int, int, int] | None:
    """Retorna (x, y, width, height) atual da janela Win32."""
    try:
        hwnd = _user32.FindWindowW(None, title)
        if not hwnd:
            return None
        r = RECT()
        if _user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top)
    except Exception:
        pass
    return None


def set_window_bounds_topmost(
    title: str,
    x: int | None = None,
    y: int | None = None,
    w: int | None = None,
    h: int | None = None,
    topmost: bool = True,
) -> None:
    """Posiciona/mantém janela acima da barra de tarefas do Windows sem roubar foco (64-bit safe)."""
    try:
        hwnd = _user32.FindWindowW(None, title)
        if not hwnd:
            return
        z_order = ctypes.c_void_p(-1 if topmost else -2)
        flags = SWP_NOACTIVATE | SWP_SHOWWINDOW
        if x is None or y is None:
            flags |= SWP_NOMOVE
            x = 0
            y = 0
        if w is None or h is None:
            flags |= SWP_NOSIZE
            w = 0
            h = 0
        _user32.SetWindowPos(hwnd, z_order, int(x), int(y), int(w), int(h), flags)
    except Exception:
        pass


def compute_panel_position(
    width: int,
    height: int,
    anchor_point: tuple[int, int] | None = None,
) -> tuple[int, int, int, int]:
    """Posiciona o painel completo em pixels FÍSICOS dentro da área útil do monitor alvo."""
    info = get_work_area_and_taskbar(anchor_point=anchor_point)
    scale = info["scale"]
    w_px = int(round(width * scale))
    h_px = min(
        int(round(height * scale)),
        max(int(round(460 * scale)), info["work_bottom"] - info["work_top"] - int(round(20 * scale))),
    )
    x = max(info["work_left"] + 12, info["work_right"] - w_px - int(round(16 * scale)))
    y = info["work_top"] + max(8, (info["work_bottom"] - info["work_top"] - h_px) // 2)
    return int(x), int(y), int(w_px), int(h_px)


WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
VK_LBUTTON = 0x01


def get_cursor_pos() -> tuple[int, int]:
    pt = POINT()
    if _user32.GetCursorPos(ctypes.byref(pt)):
        return int(pt.x), int(pt.y)
    return 0, 0


def is_left_mouse_down() -> bool:
    return bool(_user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)


def enable_dpi_awareness() -> None:
    """Ativa DPI-Awareness nativo antes de criar a janela para alinhamento 1:1 com a barra de tarefas."""
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def set_app_user_model_id(app_id: str = "GitWatch.Desktop.App.1") -> None:
    """Define identidade própria do processo na barra de tarefas do Windows (evita ícone do Python)."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def apply_window_icon(title: str, ico_path: str) -> None:
    """Aplica o ícone .ico customizado diretamente na janela Win32 (64-bit safe)."""
    try:
        hwnd = _user32.FindWindowW(None, title)
        if not hwnd:
            return
        hicon_big = _user32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        hicon_small = _user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        if hicon_big:
            _user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
        if hicon_small:
            _user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
    except Exception:
        pass


def set_window_topmost(title: str, topmost: bool) -> None:
    set_window_bounds_topmost(title, None, None, None, None, topmost=topmost)
