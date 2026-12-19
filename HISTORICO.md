# Diário de Arquitetura e Evolução — HISTORICO.md

Este documento registra as decisões de engenharia, marcos de entrega e evolução técnica do projeto **GitWatch**.

---

### [2026-12-18] - Marco 01: Arquitetura Inicial Desktop Portable (GitWatch)
- **Status / Objetivo / Motivação:** Entrega inicial estável do aplicativo Windows portable **GitWatch**, oferecendo monitoramento multi-repositório em tempo real (visual estilo Source Control + Git Graph), modo barra flutuante sobre a barra de tarefas (inspirado em *Task Bar Hero*), ícone na bandeja do sistema e notificações Toast nativas do Windows.
- **Decisões Técnicas / Ações Realizadas:**
  - Shell desktop leve usando `pywebview` (Microsoft Edge WebView2 nativo) com janela frameless e alternância instantânea entre **Painel Completo** e **Modo Barra**.
  - Backend modular `/backend` (FastAPI + WebSocket + `watchfiles`) rodando em `127.0.0.1` com porta efêmera e autenticação por token de sessão efêmero (`X-GitWatch-Token`).
  - Motor Git 100% assíncrono (`create_subprocess_exec`, `CREATE_NO_WINDOW`, `GIT_TERMINAL_PROMPT=0`) com proteção contra *Command Injection*, *Argument Injection* e *Path Traversal*.
  - Frontend modular `/frontend` (React 18 + Vite) em tema escuro estilo Antigravity IDE com ações rápidas (`Fetch`, `Pull`, `Push`, `Stage/Unstage`, `Commit`, `Commit & Push`), visualizador de `diff` colorido e timeline unificada em tempo real.
  - Integração nativa Windows (`tray.py` com badge dinâmico, `notifications.py` com deduplicação idempotente, `win32_utils.py` com detecção de taskbar e mutex de instância única).
  - Auditoria persistente em `/logs/`, configuração atômica em `/data/config.json` e inicializador silencioso `iniciar.bat`.
- **Documentação Relacionada:** [doc/01_arquitetura_inicial_gitwatch.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/01_arquitetura_inicial_gitwatch.md)

---

### [2026-12-18] - Marco 02: Correção do `iniciar.bat` e Log de Crash Silencioso
- **Status / Objetivo / Motivação:** Corrigir o fechamento imediato do `iniciar.bat` (código `255` no `cmd.exe`) e garantir visibilidade de erros futuros ao iniciar via `pythonw.exe`.
- **Decisões Técnicas / Ações Realizadas:**
  - Removidos parênteses não escapados `(React/Vite)` que quebravam prematuramente o bloco `if (...)` em `iniciar.bat`.
  - Adicionado handler global em `backend/launcher.py` para gravar exceções em `logs/crash.log` e exibir `MessageBoxW` caso falhe sob `pythonw.exe`.
  - Ajustado `ws="auto"` no `uvicorn.Config` para eliminar aviso de depreciação.
  - Atualizada referência de caminho após movimentação para `C:\Users\Filipe\Documents\Google Antigravity\GitWatch`.
- **Documentação Relacionada:** [doc/02_correcao_iniciar_bat_e_crash_log.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/02_correcao_iniciar_bat_e_crash_log.md)

---

### [2026-12-18] - Marco 03: Conta GitHub, Ícone Próprio na Barra e Commit por IA
- **Status / Objetivo / Motivação:** Permitir login/logout seguro de conta GitHub para troca ou compartilhamento portable, exibir ícone próprio do GitWatch na barra de tarefas (em vez do Python) e gerar mensagens de commit por IA.
- **Decisões Técnicas / Ações Realizadas:**
  - Criado cofre nativo `backend/core/vault.py` sobre o Windows Credential Manager (`advapi32.dll`) para armazenar PAT GitHub e API Keys de IA criptografados.
  - Criado `backend/services/account_service.py` e rotas `/api/account/login` e `/api/account/logout`, injetando credencial via `GIT_CONFIG_*` em memória no `git_service.py`.
  - Criado `backend/services/ai_service.py` com suporte a Gemini (grátis), Groq (grátis), OpenAI e Ollama (local), filtro automático de arquivos sensíveis e botão **Generate** em cada `RepoCard`.
  - Gerado `assets/gitwatch.ico` multi-resolução e aplicado `SetCurrentProcessExplicitAppUserModelID` + `WM_SETICON` para substituir o ícone do Python na barra de tarefas.
  - Adicionadas abas **Conta** e **IA** no `SettingsDrawer.jsx` e atualizado CSP `img-src` para avatares do GitHub.
- **Documentação Relacionada:** [doc/03_conta_github_icone_proprio_e_commit_ia.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/03_conta_github_icone_proprio_e_commit_ia.md)

---

### [2026-12-18] - Marco 04: Barra Fixa sobre a Taskbar e Trava de Posição
- **Status / Objetivo / Motivação:** Encaixar o GitWatch permanentemente no espaço livre da barra de tarefas do Windows 11 (entre ícones centrais e a bandeja `^`, estilo *Task Bar Hero*), impedindo que a barra de tarefas o cubra ao receber clique.
- **Decisões Técnicas / Ações Realizadas:**
  - `win32_utils.py` agora detecta `TrayNotifyWnd` para alinhar o widget pixel-perfect ao lado do `^` da bandeja e define `dock_position = "overlay"` por padrão.
  - Adicionado `_topmost_keeper_loop()` (`0.35s`, `SWP_NOACTIVATE`) em `launcher.py` para manter o widget sempre acima da barra do Windows 11 sem roubar foco.
  - Adicionados trava/destrava persistente (`🔒/🔓` salvando `x, y` via `GetWindowRect`), botão **Encaixar** (`Pin`) e rótulo explícito **`Barra`** na `TitleBar.jsx`.
  - Reduzido `min_size` da janela para `(260, 34)` e compactados os pills de repositório (`38px` de altura) para exibir os 4 projetos lado a lado dentro do vão da barra.
- **Documentação Relacionada:** [doc/04_barra_tarefas_fixa_e_trava_posicao.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/04_barra_tarefas_fixa_e_trava_posicao.md)

---

### [2026-12-18] - Marco 05: Correção de Double-Scaling DPI no Modo Barra
- **Status / Objetivo / Motivação:** Corrigir o bug em que clicar em **Barra** jogava a janela para fora da tela (`y=1438` em monitor `1920×1200` com escala `125%`).
- **Decisões Técnicas / Ações Realizadas:**
  - Eliminado o uso de `pywebview.move()`/`resize()` (que multiplicava coordenadas já físicas por `1.25x`) em favor de `SetWindowPos` direto via `set_window_bounds_topmost`.
  - Atualizados `compute_taskbar_position` e `compute_panel_position` para retornar `(x, y, w_px, h_px)` em pixels físicos exatos com folga vertical/horizontal calculada pelo DPI do monitor.
  - Adicionado `clamp_rect_to_screen()` para impedir que posições salvas fiquem fora da tela visível.
  - Declarados `argtypes`/`restype` 64-bit explícitos em `SetWindowPos`, `FindWindowW`, `FindWindowExW`, `GetWindowRect`, `LoadImageW` e `SendMessageW` (corrigindo erro Win32 `1400` onde `HWND_TOPMOST=-1` era truncado para 32-bit).
  - Ativado `enable_dpi_awareness()` no início do `launcher.py`.
- **Documentação Relacionada:** [doc/05_correcao_dpi_barra_tarefas.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/05_correcao_dpi_barra_tarefas.md)

---

### [2026-12-18] - Marco 06: Arraste Livre, Redimensionamento e Rótulos Curtos na Barra
- **Status / Objetivo / Motivação:** Permitir mover livremente e redimensionar a largura da barra sobre a taskbar do Windows 11, evitando sobrepor ícones de aplicativos e cortar o 4º projeto.
- **Decisões Técnicas / Ações Realizadas:**
  - Implementados `begin_drag()` e `begin_resize("left" | "right")` em `launcher.py` usando `GetCursorPos()` + `GetAsyncKeyState(VK_LBUTTON)` (`~80fps`) e `SetWindowPos`, com persistência automática em `config.json`.
  - Adicionadas alças de redimensionamento (`ew-resize`) nas bordas esquerda/direita e ocultada a barra de rolagem horizontal em `TaskbarBar.jsx` / `styles.css`.
  - Adicionado `buildShortLabels()` para remover prefixo comum (ex.: `Actum_`) apenas na visualização compacta, mantendo nome completo no tooltip.
  - Reduzida largura padrão de encaixe para não invadir os ícones centralizados da taskbar.
- **Documentação Relacionada:** [doc/06_arrastar_e_redimensionar_barra.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/06_arrastar_e_redimensionar_barra.md)

---

### [2026-12-18] - Marco 07: Painel Expandido Sempre Livre para Mover
- **Status / Objetivo / Motivação:** Evitar que o cadeado da barra compacta (`taskbar_locked`) impeça mover a janela quando expandida no modo painel completo.
- **Decisões Técnicas / Ações Realizadas:**
  - Atualizado `_start_interactive_drag()` em `backend/launcher.py` para ignorar `taskbar_locked`, manter `topmost=False` e salvar em `panel_bounds` quando em modo `panel` (preservando intacta a trava/posição de `taskbar_bounds`).
  - `TitleBar.jsx` passou a usar diretamente o arraste nativo Win32 (`begin_drag()`).
- **Documentação Relacionada:** [doc/07_painel_expandido_sempre_destravado.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/07_painel_expandido_sempre_destravado.md)

---

### [2026-12-18] - Marco 08: Atualização do Modelo Padrão do Gemini (`gemini-3.5-flash-lite`)
- **Status / Objetivo / Motivação:** Corrigir erro `HTTP 404` do Gemini para novas chaves de API (`gemini-2.5-flash` descontinuado pelo Google).
- **Decisões Técnicas / Ações Realizadas:**
  - Atualizado modelo padrão para `gemini-3.5-flash-lite` no backend, frontend e `data/config.json`.
  - Adicionado fallback automático em caso de `404` e normalização de prefixo `models/` em `ai_service.py`.
  - Melhorado prompt para lidar com arquivos vazios recém-criados.
- **Documentação Relacionada:** [doc/08_atualizacao_modelo_gemini_35_flash_lite.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/08_atualizacao_modelo_gemini_35_flash_lite.md)

---

### [2026-12-18] - Marco 09: Adição de `.gitignore` do Repositório
- **Status / Objetivo / Motivação:** Corrigir erro `Permission denied` em `data/webview/EBWebView/Default/Network/Cookies` e impedir o envio de 9.300+ arquivos de ambiente local ao publicar o GitWatch no GitHub.
- **Decisões Técnicas / Ações Realizadas:**
  - Criado `.gitignore` na raiz excluindo `.venv/`, `__pycache__/`, `frontend/node_modules/`, `frontend/dist/`, `data/`, `logs/`, `.env`/chaves e temporários do Windows.
  - Garantido que `iniciar.bat` recria `.venv` e `frontend/dist` automaticamente em qualquer máquina que clonar o projeto.
- **Documentação Relacionada:** [doc/09_gitignore_repositorio.md](file:///C:/Users/Filipe/Documents/Google%20Antigravity/GitWatch/doc/09_gitignore_repositorio.md)
