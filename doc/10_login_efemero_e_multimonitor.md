# Memorial Técnico 10 — Autenticação Efêmera na Inicialização e Suporte Multi-Monitor

**Data:** 2026-12-21  
**Marco:** 10  
**Escopo:** Eliminar persistência/vazamento de credenciais dentro do aplicativo (garantindo inicialização sempre deslogada com tela obrigatória de login e sessão 100% em RAM) e corrigir o posicionamento/arraste da janela em múltiplos monitores.

---

## 1. Motivação

1. **Segurança e Isolamento de Credenciais:** Anteriormente, o GitWatch iniciava em `mode="system"`, aproveitando silenciosamente o **Git Credential Manager (GCM)** global do computador e persistindo tokens no Windows Credential Manager (`vault.py`), metadados de conta em `data/config.json` e cookies/cache em `data/webview`. Ao baixar ou compartilhar o aplicativo, outro usuário já o encontrava logado ou com credenciais acopladas.
2. **Suporte a Múltiplos Monitores:** As funções `get_work_area_and_taskbar()` e `clamp_rect_to_screen()` utilizavam `GetSystemMetrics(0/1)` e `SPI_GETWORKAREA` (restritos ao monitor principal), bloqueando o arraste para monitores secundários (com coordenadas negativas ou acima da largura primária) e ignorando a posição salva de `panel_bounds` ao alternar de modo ou reiniciar.

---

## 2. Decisões Técnicas

### A. Sessão 100% Efêmera em Memória RAM e Gate de Login (`vault.py`, `account_service.py`, `git_service.py`, `monitor_service.py`, `api.py`)
- **`backend/core/vault.py`:** Substituída a gravação persistente no Windows Credential Manager por armazenamento exclusivo em memória RAM (`_ram_secrets` protegido por `threading.Lock`). Adicionada `purge_persisted_secrets()` (`CredEnumerateW("GitWatch:*")` + `CredDeleteW`) executada no boot, logout e shutdown para apagar quaisquer credenciais legadas.
- **`backend/core/config.py`:** Removida a chave `github_account` do `DEFAULT_CONFIG` e adicionada limpeza automática caso exista em um `config.json` antigo.
- **`backend/services/git_service.py`:** Definido `GCM_INTERACTIVE="never"` por padrão e injetado `credential.helper=""` via `GIT_CONFIG_*` em memória junto com `http.https://github.com/.extraheader`, exigindo token ativo em RAM (`GitError` se deslogado) e impedindo reaproveitamento silencioso de credenciais da máquina.
- **`backend/services/monitor_service.py` e `backend/routes/api.py`:** O monitoramento remoto/local só inicia após autenticação (`is_authenticated()`). Enquanto deslogado, `get_snapshot()` retorna `authenticated: false` com listas vazias e todas as rotas protegidas (`/api/repos/*`, `/api/actions/*`, `/api/folders*`, `/api/settings`, `/api/ai/*`, `/api/logs`) retornam HTTP `401`.
- **`backend/launcher.py`:** Alterado `webview.start` para `private_mode=True` (sem persistência de cookies/sessão em `data/webview`) e adicionado `open_github_token_page()` na bridge desktop.

### B. Tela de Login Obrigatória e Controles no Frontend (`LoginScreen.jsx`, `TitleBar.jsx`, `SettingsDrawer.jsx`, `App.jsx`)
- Criado `frontend/src/components/LoginScreen.jsx`, exibido sempre que `!authenticated`. Permite colar o Personal Access Token (PAT) ou abrir diretamente a página de geração no GitHub com permissão `repo` e `read:user`.
- Atualizado `TitleBar.jsx` para exibir o usuário logado (`@login` + avatar) e botão direto de **Deslogar**, mantendo a barra de título arrastável mesmo na tela de login.
- Atualizado `SettingsDrawer.jsx` e `App.jsx` para refletir o modelo efêmero em RAM e limpar estado de UI ao encerrar a sessão.

### C. Suporte Multi-Monitor Real (`win32_utils.py`, `launcher.py`)
- **`backend/desktop/win32_utils.py`:** Implementadas `get_all_monitors()` (`EnumDisplayMonitors` + `GetMonitorInfoW`), `get_monitor_at_point()` (`MonitorFromPoint`) e `get_monitor_scale()` (`GetDpiForMonitor` via `shcore.dll`).
- `get_work_area_and_taskbar(anchor_point)` agora detecta `Shell_TrayWnd` (monitor principal) e `Shell_SecondaryTrayWnd` (monitores secundários).
- `clamp_rect_to_screen(..., allow_straddle=True)` permite atravessar livremente entre monitores adjacentes (inclusive com coordenadas negativas ou alturas distintas) mantendo a janela dentro da área visível ao soltar (`allow_straddle=False`).
- **`backend/launcher.py`:** `_start_interactive_drag()` usa `allow_straddle=True` com `SWP_NOSIZE` para transição Per-Monitor DPI; `_handle_window_mode("panel")`, `_after_window_ready()` e `_snap_taskbar_to_tray()` respeitam o monitor atual e restauram `panel_bounds` salvos. Adicionada `focus_existing_window()` em `win32_utils.py` para restaurar e trazer para frente uma instância já aberta na bandeja ao executar `iniciar.bat` novamente.
