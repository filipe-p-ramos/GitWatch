# Memorial Técnico 05 — Correção de Double-Scaling DPI no Modo Barra

**Data:** 2026-12-18  
**Marco:** 05  
**Escopo:** Correção definitiva do bug em que o widget **GitWatch** sumia para fora da tela ao clicar no botão **Barra** em monitores Windows com escala DPI (ex.: `125%`).

---

## 1. Diagnóstico (Causa Raiz Comprovada)

Inspeção da janela ao vivo (`HWND=591820`) no monitor `1920×1200` com escala **`125%` (`120 DPI`)**:

- `GitWatch` roda como `SystemAware (1)` — ou seja, `GetWindowRect` e `Shell_TrayWnd` já operam em pixels físicos:
  - `Shell_TrayWnd`: `(0, 1140) → (1920, 1200)` (`h = 60px`)
  - `TrayNotifyWnd`: `(1599, 1140) → (1920, 1200)`
- Ao chamar `window.move(x, y)` e `window.resize(w, h)` do `pywebview` (WinForms), a biblioteca multiplicou novamente os valores já físicos por **`1.25`**:
  - `y = 1150 * 1.25 = 1438` (**238px abaixo da borda inferior do monitor!**)
  - `right = 1592 * 1.25 = 1990` (**70px além da borda direita!**)
- Resultado: a janela continuava visível (`visible=1, iconic=0`), mas completamente fora da área visível do monitor, dando a impressão de ter minimizado/sumido.

## 2. Solução Aplicada

1. **Remoção do `window.move()` / `window.resize()`** para posicionamento em `backend/launcher.py`: todo posicionamento agora usa exclusivamente **Win32 `SetWindowPos`** (`set_window_bounds_topmost`) com coordenadas físicas exatas.
2. **Escala DPI explícita** em `compute_taskbar_position` e `compute_panel_position` (`backend/desktop/win32_utils.py`), retornando `(x, y, w_px, h_px)` já ajustados para o fator `scale` do monitor.
3. **Trava de segurança `clamp_rect_to_screen()`**: garante que nenhuma coordenada salva deixe a janela fora da tela visível mesmo após troca de monitor ou resolução.
4. **Assinaturas 64-bit explícitas no `ctypes` (`argtypes`/`restype`):** descoberto erro Win32 `1400 (ERROR_INVALID_WINDOW_HANDLE)` causado por passar `HWND_TOPMOST = -1` como `int` 32-bit em vez de `c_void_p(-1)` no Python 64-bit; também blindados `FindWindowW`, `FindWindowExW`, `GetWindowRect`, `LoadImageW` e `SendMessageW` (corrigindo simultaneamente o `SetWindowPos`, o keeper *topmost* e o ícone da barra de tarefas!).
5. Validação real do `GetWindowRect` do `GitWatch` em execução sobre a barra de tarefas (`y` dentro de `1140..1200` e `right <= 1599`).
