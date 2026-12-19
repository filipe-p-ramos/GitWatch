from __future__ import annotations

import ctypes
from ctypes import wintypes

# Constantes Win32
SPI_GETWORKAREA = 0x0030
ERROR_ALREADY_EXISTS = 183
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
SWP_NOACTIVATE = 0x0010


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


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


def get_work_area_and_taskbar() -> dict[str, int]:
    """Retorna dimensões da área útil, da barra de tarefas e da bandeja (TrayNotifyWnd)."""
    user32 = ctypes.windll.user32
    screen_w = int(user32.GetSystemMetrics(0))
    screen_h = int(user32.GetSystemMetrics(1))

    work = RECT()
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0)

    taskbar_hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    tb_rect = RECT()
    if taskbar_hwnd and user32.GetWindowRect(taskbar_hwnd, ctypes.byref(tb_rect)):
        tb_top = int(tb_rect.top)
        tb_bottom = int(tb_rect.bottom)
        tb_left = int(tb_rect.left)
        tb_right = int(tb_rect.right)
        tb_height = max(0, tb_bottom - tb_top)
    else:
        tb_top = int(work.bottom)
        tb_bottom = screen_h
        tb_left = 0
        tb_right = screen_w
        tb_height = max(0, screen_h - int(work.bottom))

    # Localiza a borda esquerda da área de relógio/bandeja (chevron ^ + idioma + relógio)
    tray_left = tb_right - 250
    if taskbar_hwnd:
        tray_hwnd = user32.FindWindowExW(taskbar_hwnd, 0, "TrayNotifyWnd", None)
        tr = RECT()
        if tray_hwnd and user32.GetWindowRect(tray_hwnd, ctypes.byref(tr)):
            if tr.left > tb_left + 100:
                tray_left = int(tr.left)

    # Fator DPI do Windows
    try:
        dpi = user32.GetDpiForSystem()
        scale = max(1.0, float(dpi) / 96.0)
    except Exception:
        scale = 1.0

    return {
        "screen_w": screen_w,
        "screen_h": screen_h,
        "work_left": int(work.left),
        "work_top": int(work.top),
        "work_right": int(work.right),
        "work_bottom": int(work.bottom),
        "tb_left": tb_left,
        "tb_top": tb_top,
        "tb_right": tb_right,
        "tb_bottom": tb_bottom,
        "tb_height": tb_height,
        "tray_left": tray_left,
        "scale": scale,
    }


def compute_taskbar_position(width: int, height: int, mode: str = "overlay") -> tuple[int, int, int, int]:
    """
    Calcula (x, y, w_px, h_px) em pixels FÍSICOS (compatível com SetWindowPos).
    Evita completamente o bug de double-scaling do pywebview em telas 125%/150%.
    - 'overlay': encaixado por cima da barra de tarefas do Windows, logo à esquerda da bandeja (^)
    - 'above': apoiado imediatamente acima da barra de tarefas
    """
    info = get_work_area_and_taskbar()
    scale = info["scale"]
    w_px = int(round(width * scale))
    h_px = int(round(height * scale))
    if mode == "overlay":
        if info["tb_height"] >= 32:
            # Garante folga vertical limpa acima e abaixo dentro da taskbar
            h_px = min(h_px, max(28, info["tb_height"] - int(round(10 * scale))))
            y = info["tb_top"] + max(0, (info["tb_height"] - h_px) // 2)
        else:
            y = max(info["work_top"] + 8, info["work_bottom"] - h_px - 4)
        # Mantém folga limpa à esquerda da seta ^ / bandeja (TrayNotifyWnd)
        x = max(info["tb_left"] + 8, info["tray_left"] - w_px - int(round(6 * scale)))
        x = min(x, info["tb_right"] - w_px - 4)
        y = min(max(y, info["tb_top"]), info["screen_h"] - h_px)
        return int(x), int(y), int(w_px), int(h_px)

    x = max(info["work_left"] + 8, info["work_right"] - w_px - int(round(12 * scale)))
    y = max(info["work_top"] + 8, info["work_bottom"] - h_px - int(round(4 * scale)))
    return int(x), int(y), int(w_px), int(h_px)


def clamp_rect_to_screen(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    """Garante que uma posição salva nunca deixe o widget fora do monitor visível."""
    info = get_work_area_and_taskbar()
    w = min(max(240, int(w)), info["screen_w"] - 16)
    h = min(max(28, int(h)), info["screen_h"] - 16)
    x = min(max(info["tb_left"], int(x)), info["screen_w"] - w)
    y = min(max(0, int(y)), info["screen_h"] - h)
    return x, y, w, h


def get_window_rect_by_title(title: str) -> tuple[int, int, int, int] | None:
    """Retorna (x, y, width, height) atual da janela Win32."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return None
        r = RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top)
    except Exception:
        pass
    return None


_user32 = ctypes.windll.user32
_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowExW.restype = wintypes.HWND
_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
_user32.GetWindowRect.restype = wintypes.BOOL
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


def set_window_bounds_topmost(title: str, x: int | None = None, y: int | None = None, w: int | None = None, h: int | None = None, topmost: bool = True) -> None:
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


def set_window_tool_style(title: str, enable: bool) -> None:
    """
    Aplica WS_EX_TOOLWINDOW (opcional para comportamento de widget flutuante)
    para permanecer estável sobre a barra sem poluir Alt+Tab.
    """
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return
        GWL_EXSTYLE = -20
        WS_EX_TOPMOST = 0x00000008
        WS_EX_TOOLWINDOW = 0x00000080
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enable:
            ex = ex | WS_EX_TOPMOST
        else:
            ex = ex & ~WS_EX_TOOLWINDOW
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
    except Exception:
        pass


def compute_panel_position(width: int, height: int) -> tuple[int, int, int, int]:
    """Posiciona o painel completo em pixels FÍSICOS dentro da área útil do monitor."""
    info = get_work_area_and_taskbar()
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


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


_user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL
_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short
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
