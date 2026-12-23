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
- **Documentação Relacionada:** [doc/01_arquitetura_inicial_gitwatch.md](doc/01_arquitetura_inicial_gitwatch.md)

---

### [2026-12-18] - Marco 02: Correção do `iniciar.bat` e Log de Crash Silencioso
- **Status / Objetivo / Motivação:** Corrigir o fechamento imediato do `iniciar.bat` (código `255` no `cmd.exe`) e garantir visibilidade de erros futuros ao iniciar via `pythonw.exe`.
- **Decisões Técnicas / Ações Realizadas:**
  - Removidos parênteses não escapados `(React/Vite)` que quebravam prematuramente o bloco `if (...)` em `iniciar.bat`.
  - Adicionado handler global em `backend/launcher.py` para gravar exceções em `logs/crash.log` e exibir `MessageBoxW` caso falhe sob `pythonw.exe`.
  - Ajustado `ws="auto"` no `uvicorn.Config` para eliminar aviso de depreciação.
  - Atualizada referência de caminho após movimentação do projeto para outra pasta local.
- **Documentação Relacionada:** [doc/02_correcao_iniciar_bat_e_crash_log.md](doc/02_correcao_iniciar_bat_e_crash_log.md)

---

### [2026-12-18] - Marco 03: Conta GitHub, Ícone Próprio na Barra e Commit por IA
- **Status / Objetivo / Motivação:** Permitir login/logout seguro de conta GitHub para troca ou compartilhamento portable, exibir ícone próprio do GitWatch na barra de tarefas (em vez do Python) e gerar mensagens de commit por IA.
- **Decisões Técnicas / Ações Realizadas:**
  - Criado cofre nativo `backend/core/vault.py` sobre o Windows Credential Manager (`advapi32.dll`) para armazenar PAT GitHub e API Keys de IA criptografados.
  - Criado `backend/services/account_service.py` e rotas `/api/account/login` e `/api/account/logout`, injetando credencial via `GIT_CONFIG_*` em memória no `git_service.py`.
  - Criado `backend/services/ai_service.py` com suporte a Gemini (grátis), Groq (grátis), OpenAI e Ollama (local), filtro automático de arquivos sensíveis e botão **Generate** em cada `RepoCard`.
  - Gerado `assets/gitwatch.ico` multi-resolução e aplicado `SetCurrentProcessExplicitAppUserModelID` + `WM_SETICON` para substituir o ícone do Python na barra de tarefas.
  - Adicionadas abas **Conta** e **IA** no `SettingsDrawer.jsx` e atualizado CSP `img-src` para avatares do GitHub.
- **Documentação Relacionada:** [doc/03_conta_github_icone_proprio_e_commit_ia.md](doc/03_conta_github_icone_proprio_e_commit_ia.md)

---

### [2026-12-18] - Marco 04: Barra Fixa sobre a Taskbar e Trava de Posição
- **Status / Objetivo / Motivação:** Encaixar o GitWatch permanentemente no espaço livre da barra de tarefas do Windows 11 (entre ícones centrais e a bandeja `^`, estilo *Task Bar Hero*), impedindo que a barra de tarefas o cubra ao receber clique.
- **Decisões Técnicas / Ações Realizadas:**
  - `win32_utils.py` agora detecta `TrayNotifyWnd` para alinhar o widget pixel-perfect ao lado do `^` da bandeja e define `dock_position = "overlay"` por padrão.
  - Adicionado `_topmost_keeper_loop()` (`0.35s`, `SWP_NOACTIVATE`) em `launcher.py` para manter o widget sempre acima da barra do Windows 11 sem roubar foco.
  - Adicionados trava/destrava persistente (`🔒/🔓` salvando `x, y` via `GetWindowRect`), botão **Encaixar** (`Pin`) e rótulo explícito **`Barra`** na `TitleBar.jsx`.
  - Reduzido `min_size` da janela para `(260, 34)` e compactados os pills de repositório (`38px` de altura) para exibir os 4 projetos lado a lado dentro do vão da barra.
- **Documentação Relacionada:** [doc/04_barra_tarefas_fixa_e_trava_posicao.md](doc/04_barra_tarefas_fixa_e_trava_posicao.md)

---

### [2026-12-18] - Marco 05: Correção de Double-Scaling DPI no Modo Barra
- **Status / Objetivo / Motivação:** Corrigir o bug em que clicar em **Barra** jogava a janela para fora da tela (`y=1438` em monitor `1920×1200` com escala `125%`).
- **Decisões Técnicas / Ações Realizadas:**
  - Eliminado o uso de `pywebview.move()`/`resize()` (que multiplicava coordenadas já físicas por `1.25x`) em favor de `SetWindowPos` direto via `set_window_bounds_topmost`.
  - Atualizados `compute_taskbar_position` e `compute_panel_position` para retornar `(x, y, w_px, h_px)` em pixels físicos exatos com folga vertical/horizontal calculada pelo DPI do monitor.
  - Adicionado `clamp_rect_to_screen()` para impedir que posições salvas fiquem fora da tela visível.
  - Declarados `argtypes`/`restype` 64-bit explícitos em `SetWindowPos`, `FindWindowW`, `FindWindowExW`, `GetWindowRect`, `LoadImageW` e `SendMessageW` (corrigindo erro Win32 `1400` onde `HWND_TOPMOST=-1` era truncado para 32-bit).
  - Ativado `enable_dpi_awareness()` no início do `launcher.py`.
- **Documentação Relacionada:** [doc/05_correcao_dpi_barra_tarefas.md](doc/05_correcao_dpi_barra_tarefas.md)

---

### [2026-12-18] - Marco 06: Arraste Livre, Redimensionamento e Rótulos Curtos na Barra
- **Status / Objetivo / Motivação:** Permitir mover livremente e redimensionar a largura da barra sobre a taskbar do Windows 11, evitando sobrepor ícones de aplicativos e cortar o 4º projeto.
- **Decisões Técnicas / Ações Realizadas:**
  - Implementados `begin_drag()` e `begin_resize("left" | "right")` em `launcher.py` usando `GetCursorPos()` + `GetAsyncKeyState(VK_LBUTTON)` (`~80fps`) e `SetWindowPos`, com persistência automática em `config.json`.
  - Adicionadas alças de redimensionamento (`ew-resize`) nas bordas esquerda/direita e ocultada a barra de rolagem horizontal em `TaskbarBar.jsx` / `styles.css`.
  - Adicionado `buildShortLabels()` para remover prefixo comum (ex.: `Actum_`) apenas na visualização compacta, mantendo nome completo no tooltip.
  - Reduzida largura padrão de encaixe para não invadir os ícones centralizados da taskbar.
- **Documentação Relacionada:** [doc/06_arrastar_e_redimensionar_barra.md](doc/06_arrastar_e_redimensionar_barra.md)

---

### [2026-12-18] - Marco 07: Painel Expandido Sempre Livre para Mover
- **Status / Objetivo / Motivação:** Evitar que o cadeado da barra compacta (`taskbar_locked`) impeça mover a janela quando expandida no modo painel completo.
- **Decisões Técnicas / Ações Realizadas:**
  - Atualizado `_start_interactive_drag()` em `backend/launcher.py` para ignorar `taskbar_locked`, manter `topmost=False` e salvar em `panel_bounds` quando em modo `panel` (preservando intacta a trava/posição de `taskbar_bounds`).
  - `TitleBar.jsx` passou a usar diretamente o arraste nativo Win32 (`begin_drag()`).
- **Documentação Relacionada:** [doc/07_painel_expandido_sempre_destravado.md](doc/07_painel_expandido_sempre_destravado.md)

---

### [2026-12-18] - Marco 08: Atualização do Modelo Padrão do Gemini (`gemini-3.5-flash-lite`)
- **Status / Objetivo / Motivação:** Corrigir erro `HTTP 404` do Gemini para novas chaves de API (`gemini-2.5-flash` descontinuado pelo Google).
- **Decisões Técnicas / Ações Realizadas:**
  - Atualizado modelo padrão para `gemini-3.5-flash-lite` no backend, frontend e `data/config.json`.
  - Adicionado fallback automático em caso de `404` e normalização de prefixo `models/` em `ai_service.py`.
  - Melhorado prompt para lidar com arquivos vazios recém-criados.
- **Documentação Relacionada:** [doc/08_atualizacao_modelo_gemini_35_flash_lite.md](doc/08_atualizacao_modelo_gemini_35_flash_lite.md)

---

### [2026-12-18] - Marco 09: Adição de `.gitignore` do Repositório
- **Status / Objetivo / Motivação:** Corrigir erro `Permission denied` em `data/webview/EBWebView/Default/Network/Cookies` e impedir o envio de 9.300+ arquivos de ambiente local ao publicar o GitWatch no GitHub.
- **Decisões Técnicas / Ações Realizadas:**
  - Criado `.gitignore` na raiz excluindo `.venv/`, `__pycache__/`, `frontend/node_modules/`, `frontend/dist/`, `data/`, `logs/`, `.env`/chaves e temporários do Windows.
  - Garantido que `iniciar.bat` recria `.venv` e `frontend/dist` automaticamente em qualquer máquina que clonar o projeto.
- **Documentação Relacionada:** [doc/09_gitignore_repositorio.md](doc/09_gitignore_repositorio.md)

---

### [2026-12-21] - Marco 10: Autenticação Efêmera na Inicialização e Suporte Multi-Monitor
- **Status / Objetivo / Motivação:** Garantir que o GitWatch sempre inicie deslogado solicitando login (sem nenhuma credencial presa no app, em disco ou reaproveitada do sistema) e permitir arrastar/posicionar livremente a janela entre múltiplos monitores.
- **Decisões Técnicas / Ações Realizadas:**
  - `vault.py`, `config.py`, `account_service.py` e `git_service.py` refatorados para manter tokens exclusivamente em memória RAM na sessão ativa, purgar credenciais legadas `GitWatch:*` do Credential Manager, isolar `credential.helper=""` / `GCM_INTERACTIVE=never` e remover `github_account` do `config.json`.
  - Adicionado bloqueio de rotas e monitoramento até login (`401` enquanto deslogado) e ativado `private_mode=True` no `pywebview`.
  - Criado `LoginScreen.jsx` e atualizado `TitleBar.jsx`, `SettingsDrawer.jsx` e `App.jsx` para exigir login ao abrir e limpar estado ao deslogar.
  - Refatorado `win32_utils.py` (`EnumDisplayMonitors`, `MonitorFromPoint`, `GetDpiForMonitor`, `Shell_SecondaryTrayWnd`) e `launcher.py` para arraste livre, encaixe e restauração de `panel_bounds` em qualquer monitor.
- **Documentação Relacionada:** [doc/10_login_efemero_e_multimonitor.md](doc/10_login_efemero_e_multimonitor.md)

---

### [2026-12-21] - Marco 11: Correção na Exclusão de Pastas Monitoradas
- **Status / Objetivo / Motivação:** Permitir excluir qualquer pasta da lista de pastas monitoradas sem que caminhos longos escondam o botão de lixeira nem ocorram falhas de comparação de caminho ou de requisição `DELETE` com body.
- **Decisões Técnicas / Ações Realizadas:**
  - Ajustados `min-width: 0`, `overflow-x: hidden` e `flex-shrink: 0` em `styles.css` (`.drawer-body`, `.setting-card`, `.folder-item`, `.icon-btn`).
  - Adicionado endpoint `POST /api/folders/remove` e suporte a query/body no `DELETE /api/folders` em `backend/routes/api.py`, com `App.jsx` e `SettingsDrawer.jsx` atualizados.
  - Normalização de caminhos (`Path.resolve()`, case-insensitive e sem barra final) em `MonitorService.remove_folder()`.
- **Documentação Relacionada:** [doc/11_correcao_exclusao_pastas_monitoradas.md](doc/11_correcao_exclusao_pastas_monitoradas.md)

---

### [2026-12-21] - Marco 12: Persistência Local de Chaves de IA em `.env`
- **Status / Objetivo / Motivação:** Evitar que o usuário precise reinserir sua chave de API de IA a cada abertura do GitWatch, mantendo total isolamento contra vazamento ao publicar ou compartilhar o repositório no GitHub.
- **Decisões Técnicas / Ações Realizadas:**
  - Adicionada leitura/gravação atômica em `.env` (`vault.py`: `GITWATCH_AI_KEY_GEMINI`, `GITWATCH_AI_KEY_GROQ`, `GITWATCH_AI_KEY_OPENAI`), protegido por `.gitignore`.
  - Mantido o token de login GitHub exclusivamente em RAM (arranque sempre deslogado) e ocultados metadados de IA antes do login em `MonitorService.get_snapshot()`.
  - Atualizada a aba **IA** em `SettingsDrawer.jsx`.
- **Documentação Relacionada:** [doc/12_persistencia_chave_ia_env.md](doc/12_persistencia_chave_ia_env.md)

---

### [2026-12-21] - Marco 13: Token GitHub Salvo Localmente no `.env` com Login Explícito
- **Status / Objetivo / Motivação:** Permitir salvar também o token de login do GitHub localmente no `.env` (ignorado pelo `.gitignore`) e atualizar todos os textos da interface que antes mencionavam armazenamento apenas em memória RAM.
- **Decisões Técnicas / Ações Realizadas:**
  - `account_service.py`, `models.py`, `monitor_service.py` e `api.py` atualizados para suportar `GITWATCH_GITHUB_TOKEN` no `.env`, `login_with_saved_token()` e `POST /api/account/remove-saved-token`, mantendo o aplicativo deslogado até confirmação do usuário e sem expor o token ao frontend.
  - `LoginScreen.jsx`, `SettingsDrawer.jsx` e `App.jsx` atualizados com textos fiéis ao armazenamento em `.env`, botão para entrar com o token salvo e opção de removê-lo do `.env`.
- **Documentação Relacionada:** [doc/13_token_github_env_login.md](doc/13_token_github_env_login.md)

---

### [2026-12-21] - Marco 14: Botões de Pasta e GitHub no Cabeçalho do Repositório
- **Status / Objetivo / Motivação:** Facilitar o acesso rápido à pasta local e ao repositório no GitHub mesmo com o card recolhido, agrupando-os na barra de título de cada repositório junto aos botões de atualização.
- **Decisões Técnicas / Ações Realizadas:**
  - `RepoCard.jsx`: movidos `FolderOpen` e `ExternalLink` de `.repo-meta-line` para `.repo-actions` com `stopAnd()` e `type="button"`.
  - `styles.css`: adicionado `.repo-actions-divider` entre os atalhos e `Fetch`/`Pull`/`Push`.
- **Documentação Relacionada:** [doc/14_botoes_pasta_github_cabecalho_repo.md](doc/14_botoes_pasta_github_cabecalho_repo.md)

---

### [2026-12-21] - Marco 15: Redesign da Tela de Login em Duas Etapas com Conta Salva
- **Status / Objetivo / Motivação:** Tornar a tela inicial mais limpa e amigável, mostrando nome, `@login` e avatar da conta salva no `.env` com os botões **Entrar** e **Entrar com outra conta** (abrindo uma segunda visão para preencher o token).
- **Decisões Técnicas / Ações Realizadas:**
  - `account_service.py` e `monitor_service.py`: metadados de exibição (`GITWATCH_GITHUB_LOGIN`, `GITWATCH_GITHUB_NAME`, `GITWATCH_GITHUB_AVATAR`) salvos no `.env` local e aquecidos em background no boot (`warm_saved_profile_sync()`), sem iniciar sessão.
  - `LoginScreen.jsx` e `styles.css`: duas telas distintas (escolha de conta salva / formulário de token com botão **Voltar**).
- **Documentação Relacionada:** [doc/15_redesign_tela_login_conta_salva.md](doc/15_redesign_tela_login_conta_salva.md)

---

### [2026-12-21] - Marco 16: Lista Dinâmica de Modelos de IA e Atalhos Diretos para Chaves
- **Status / Objetivo / Motivação:** Evitar digitação manual e erros de versão no nome do modelo de IA e facilitar o acesso direto à página oficial de geração de chave de cada provedor (Gemini, Groq, OpenAI e Ollama).
- **Decisões Técnicas / Ações Realizadas:**
  - `ai_service.py`, `models.py`, `monitor_service.py` e `api.py`: criado endpoint autenticado `POST /api/ai/models` consultando as APIs ao vivo dos provedores (com fallback `SUGGESTED_MODELS`).
  - `launcher.py`: adicionada `open_external_url()` com allowlist explícita de domínios HTTPS.
  - `SettingsDrawer.jsx` e `styles.css`: `<select>` dinâmico de modelos com botão `↻` de atualização e botão contextual para abrir a página oficial do provedor selecionado.
- **Documentação Relacionada:** [doc/16_modelos_ia_dinamicos_e_links_chaves.md](doc/16_modelos_ia_dinamicos_e_links_chaves.md)

---

### [2026-12-21] - Marco 17: Auto-Altura do Campo de Mensagem de Commit
- **Status / Objetivo / Motivação:** Evitar corte visual da segunda linha em mensagens de commit geradas pela IA ou digitadas manualmente no `RepoCard`.
- **Decisões Técnicas / Ações Realizadas:**
  - `RepoCard.jsx`: auto-resize dinâmico da `<textarea>` (`28px` vazia; `48px`–`112px` quando preenchida).
  - `styles.css`: ajustes em `.commit-input-wrap`, `.commit-input.has-text` e alinhamento superior do botão `.ai-gen-btn`.
- **Documentação Relacionada:** [doc/17_autoaltura_campo_commit.md](doc/17_autoaltura_campo_commit.md)

---

### [2026-12-21] - Marco 18: Botão `Push All` na Barra de Resumo
- **Status / Objetivo / Motivação:** Permitir enviar (push) todos os commits pendentes de todos os projetos com um único clique diretamente no indicador `↑ X p/ push`.
- **Decisões Técnicas / Ações Realizadas:**
  - `monitor_service.py` e `api.py`: adicionados `ahead_commits`, `MonitorService.push_all()` e rota autenticada `POST /api/actions/push-all`.
  - `App.jsx` e `styles.css`: `.stat-pill.ahead` transformado em botão interativo com estado `Enviando...` e tooltip informativo.
- **Documentação Relacionada:** [doc/18_botao_push_all_resumo.md](doc/18_botao_push_all_resumo.md)

---

### [2026-12-22] - Marco 19: Rebuild Automático do Frontend no `iniciar.bat`
- **Status / Objetivo / Motivação:** Corrigir dessincronização pós-`git pull` em que o backend novo (exigindo login) rodava com um bundle antigo em `frontend/dist/` (anterior à `LoginScreen`), impedindo o usuário de visualizar a tela de login.
- **Decisões Técnicas / Ações Realizadas:**
  - Recompilado `frontend/dist/` com `npm run build` para sincronizar imediatamente com os Marcos 10–18.
  - Atualizado `iniciar.bat` com verificação automática de timestamps (`LastWriteTimeUtc`) entre `frontend/src`, `frontend/index.html`, `frontend/vite.config.js`, `package*.json` e `frontend/dist/index.html`, executando `npm install` / `npm run build` somente quando necessário (mantendo arranque rápido).
  - Fluxo refatorado com `goto` e tratamento de erro explícito para evitar regressões de parsing no `cmd.exe`.
- **Documentação Relacionada:** [doc/19_rebuild_automatico_frontend_iniciar_bat.md](doc/19_rebuild_automatico_frontend_iniciar_bat.md)

---

### [2026-12-23] - Marco 20: Configurações Completas de Notificações e Reorganização da Barra Superior
- **Status / Objetivo / Motivação:** Criar uma aba dedicada de **Notificações** com todas as configurações nativas suportadas pelo GitWatch (Windows Toast, eventos, som, duração, agrupamento, cooldown, ícone, avisos internos, teste e atalho do Windows) e reorganizar a barra superior (`TitleBar`) na ordem desejada (`GitWatch` → `Barra` → demais botões).
- **Decisões Técnicas / Ações Realizadas:**
  - `config.py`, `models.py`, `monitor_service.py` e `api.py`: adicionadas 10 novas opções validadas via Pydantic (`notify_on_remote_commits`, `notify_on_errors`, `notify_on_sync_actions`, `notification_sound`, `notification_duration`, `notification_show_icon`, `notification_group_summary`, `notification_max_per_cycle`, `notification_cooldown_seconds`, `in_app_toasts_enabled`), ativado o disparo real de `notify_on_local_changes` com cooldown anti-spam no `_watch_loop` e criada a rota protegida `POST /api/notifications/test`.
  - `notifications.py`, `tray.py` e `launcher.py`: geração automática de `assets/gitwatch_toast.png`, suporte a som (incluindo `silent` nativo `<audio silent="true" />`), duração curta/longa, sanitização contra *XML/CDATA Breakout* e *PowerShell Injection*, e atalho seguro `ms-settings:notifications`.
  - `TitleBar.jsx`, `SettingsDrawer.jsx`, `App.jsx` e `styles.css`: barra superior reorganizada (`GitWatch` → `Barra` → área arrastável → `@usuario` clicável → `Fetch` → `Pasta` → `Configurações` → `Sair` | `Minimizar` → `Ocultar`), nova aba **Notificações** com toggle switches e bundle `frontend/dist/` recompilado.
- **Documentação Relacionada:** [doc/20_configuracoes_notificacoes_e_reorganizacao_titlebar.md](doc/20_configuracoes_notificacoes_e_reorganizacao_titlebar.md)

---

### [2026-12-23] - Marco 21: Reorganização da Barra Superior, Fechamento Real e Clone do GitHub
- **Status / Objetivo / Motivação:** Colocar `@usuario` antes do botão `Barra`, remover botões redundantes do header (`Fetch`, `Pasta`, `Deslogar`), separar **Fechar de verdade (`×`)** de **Minimizar para o relógio (bandeja)**, subir `Pasta` para a barra de resumo e permitir buscar/clonar repositórios diretamente da conta GitHub.
- **Decisões Técnicas / Ações Realizadas:**
  - `account_service.py`, `git_service.py`, `models.py`, `monitor_service.py` e `api.py`: criadas rotas protegidas `GET /api/github/repos`, `POST /api/github/pick-destination` e `POST /api/github/clone`, com validação estrita de URL HTTPS do GitHub (`validate_github_clone_url`), autenticação via `GIT_CONFIG_*` em memória, `--` anti-*Argument Injection*, checagem anti-*Path Traversal* e auditoria `GITHUB_CLONE`.
  - `launcher.py`: `_on_closing()` agora encerra o aplicativo completamente (limpando segredos, tray e servidor), mantendo `hide_to_tray()` dedicado ao botão de bandeja/relógio.
  - `TitleBar.jsx`, `CloneGithubDrawer.jsx`, `App.jsx`, `SettingsDrawer.jsx` e `styles.css`: nova ordem (`GitWatch` → `@usuario` → `Barra` → `Configurações` | `Minimizar` → `Relógio/Bandeja` → `Fechar`), `Pasta` e `GitHub` na barra de resumo, novo modal de importação/clone do GitHub e `frontend/dist/` recompilado.
- **Documentação Relacionada:** [doc/21_reorganizacao_header_fechar_real_e_clonar_github.md](doc/21_reorganizacao_header_fechar_real_e_clonar_github.md)

---

### [2026-12-23] - Marco 22: Higienização para Repositório Público
- **Status / Objetivo / Motivação:** Preparar o repositório para visibilidade pública após auditoria completa de segredos (confirmando **zero** tokens, chaves ou senhas reais nos arquivos atuais e em todo o histórico Git).
- **Decisões Técnicas / Ações Realizadas:**
  - Removidos caminhos locais absolutos com nome de usuário Windows e links locais em `config.py`, `launcher.py`, `HISTORICO.md`, `doc/01` e `doc/02`.
  - Convertidos todos os links de documentação no `HISTORICO.md` para links relativos (`doc/XX_...md`), compatíveis com o GitHub.
  - Reforçado `.gitignore` (UTF-8 limpo, `*.pfx`, `*.p12`, `*.kdbx`, `credentials*.json`, `client_secret*.json`, `*.db`, `*.sqlite*`, exceção `!.env.example`) e criado `.env.example` vazio.
- **Documentação Relacionada:** [doc/22_higienizacao_repositorio_publico.md](doc/22_higienizacao_repositorio_publico.md)

---

### [2026-12-23] - Marco 23: Inicializador Nativo `GitWatch.exe` com Ícone Próprio
- **Status / Objetivo / Motivação:** Substituir a experiência visual de abrir pelo `.bat` por um executável leve com ícone próprio (`GitWatch.exe`, sem console preto), mantendo o repositório público livre de binários compilados.
- **Decisões Técnicas / Ações Realizadas:**
  - Criado `backend/desktop/GitWatchLauncher.cs` (C# nativo compilado com `csc.exe` do Windows, `/target:winexe`, ícone `assets\gitwatch.ico` embutido, **29 KB**), com detecção dinâmica de pasta e verificação instantânea de timestamps do frontend (`pythonw.exe` direto quando em dia, fallback para `iniciar.bat` quando precisa instalar/recompilar).
  - Atualizado `iniciar.bat` para gerar `GitWatch.exe` automaticamente na máquina local se ainda não existir.
  - Adicionados `GitWatch.exe` e `*.lnk` ao `.gitignore`.
- **Documentação Relacionada:** [doc/23_launcher_nativo_gitwatch_exe.md](doc/23_launcher_nativo_gitwatch_exe.md)

---

### [2026-12-23] - Marco 24: Gerenciador Fácil para Remover e Restaurar Repositórios
- **Status / Objetivo / Motivação:** Permitir remover um repositório específico da lista (como `GitWatch`) mesmo quando ele divide a mesma pasta pai com outros projetos, com acesso rápido direto na barra de resumo ao lado de **Pasta**, **GitHub** e **Fetch**.
- **Decisões Técnicas / Ações Realizadas:**
  - `config.py`, `models.py`, `monitor_service.py` e `api.py`: adicionados `ignored_repos`, `action_remove_repo()` (remove entrada direta ou oculta individualmente sem afetar irmãos da pasta pai), `action_restore_ignored_repo()` e rotas protegidas `POST /api/repos/{repo_id}/remove` e `POST /api/repos/restore`.
  - `ManageReposDrawer.jsx`, `App.jsx` e `styles.css`: adicionado botão compacto de lixeira na barra de resumo e modal dedicado com remoção em 1 clique, aviso de que nada é apagado do disco, seção para **Restaurar** itens ocultados e gerenciamento de pastas raiz.
- **Documentação Relacionada:** [doc/24_gerenciador_remover_restaurar_repositorios.md](doc/24_gerenciador_remover_restaurar_repositorios.md)

---

### [2026-12-23] - Marco 25: Compactação da Barra de Resumo e Rótulo no Botão Excluir
- **Status / Objetivo / Motivação:** Evitar quebra em duas linhas e corte lateral na `.summary-bar` quando há atualizações remotas, transformar `Remoto em dia` em ícone quadradinho verde com tooltip e padronizar o botão da lixeira com o rótulo **Excluir**.
- **Decisões Técnicas / Ações Realizadas:**
  - `App.jsx` e `styles.css`: `Remoto em dia` substituído por ícone quadradinho verde (`24×24px`, `Check`, tooltip completo), indicadores compactados (`↓ N` já faz `Pull All`, `● N`, `↑ N` faz `Push All`), botão `Pull All` redundante removido e 4 ações padronizadas em uma linha (**`Pasta`**, **`GitHub`**, **`Fetch`**, **`Excluir`**).
  - `config.py` e `launcher.py`: largura padrão do painel ajustada de `440px` para **`465px`** (`465×820`, meio-termo equilibrado) para oferecer mais espaço horizontal na barra de resumo e na timeline.
  - Bundle `frontend/dist/` recompilado via `npm run build`.
- **Documentação Relacionada:** [doc/25_compactacao_summary_bar_e_rotulo_excluir.md](doc/25_compactacao_summary_bar_e_rotulo_excluir.md)

---

### [2026-12-23] - Marco 26: README Público e Capturas de Tela Higienizadas
- **Status / Objetivo / Motivação:** Preparar a apresentação do repositório no GitHub para visibilidade pública com visual limpo, documentação atualizada e prints reais sem expor projetos privados.
- **Decisões Técnicas / Ações Realizadas:**
  - Geradas capturas em `assets/screenshots/painel-principal.png` (com Gaussian Blur duplo aplicado nos 4 repositórios privados e nas 12 linhas privadas da timeline, mantendo apenas `GitWatch` legível) e `assets/screenshots/notificacoes.png`.
  - Reescrito `README.md` com galeria lado a lado, badges, explicação clara da geração local do `GitWatch.exe` pelo `iniciar.bat`, seção de `.env` (referenciando `.env.example`), segurança e estrutura de pastas.
- **Documentação Relacionada:** [doc/26_readme_publico_e_screenshots.md](doc/26_readme_publico_e_screenshots.md)

---

### [2026-12-23] - Marco 27: Aba Sobre, Aviso no `iniciar.bat` e Release `v0.2.0`
- **Status / Objetivo / Motivação:** Exibir versão, créditos e links do desenvolvedor em uma aba **Sobre** dedicada, avisar claramente o usuário quando `iniciar.bat` compilar `GitWatch.exe` e publicar a primeira release oficial `v0.2.0` no GitHub.
- **Decisões Técnicas / Ações Realizadas:**
  - `SettingsDrawer.jsx`, `styles.css` e `launcher.py`: nova aba **Sobre** consultando `/api/health`, links seguros (`github.com/filipe-p-ramos`, `ramoslab.tec.br`, `github.com/filipe-p-ramos/GitWatch`) e inclusão de `ramoslab.tec.br` na allowlist `allowed_hosts` de `open_external_url()`.
  - `iniciar.bat`: exibe mensagem destacada após compilar `GitWatch.exe` pela primeira vez (`timeout /t 6`).
- **Documentação Relacionada:** [doc/27_aba_sobre_e_aviso_launcher_bat.md](doc/27_aba_sobre_e_aviso_launcher_bat.md)

---

### [2026-12-23] - Marco 28: Instalador Gráfico `GitWatch-Setup-v0.2.0.exe`
- **Status / Objetivo / Motivação:** Substituir o launcher solto anexado na Release `v0.2.0` por um **instalador real** e autônomo (`GitWatch-Setup-v0.2.0.exe`), permitindo instalar o GitWatch a partir de qualquer pasta (ex.: `Downloads`) sem precisar clonar o repositório nem ter Node.js.
- **Decisões Técnicas / Ações Realizadas:**
  - `installer/GitWatchSetup.cs`: instalador gráfico em C# WinForms (tema escuro nativo, sem exigir Admin, extração segura anti-*Zip Slip*, preservação de `.env`/`config.json`, criação automática de `.venv` + `pip install`, atalhos na Área de Trabalho e Menu Iniciar).
  - `installer/build_installer.ps1`: empacota apenas arquivos públicos (incluindo `frontend/dist/` pré-compilado e `GitWatch.exe`) com trava que aborta caso qualquer arquivo sensível apareça no staging — resultado final: **`279.5 KB`** (`50` entradas, `0` proibidas).
  - Atualizada a Release `v0.2.0` no GitHub (removido `GitWatch.exe` solto e publicado `GitWatch-Setup-v0.2.0.exe`), atualizado `README.md` e reforçado `.gitignore`.
- **Documentação Relacionada:** [doc/28_instalador_self_extracting_setup.md](doc/28_instalador_self_extracting_setup.md)

---

### [2026-12-23] - Marco 29: Tema Claro no Instalador `GitWatch-Setup`
- **Status / Objetivo / Motivação:** Trocar o tema escuro do instalador gráfico `GitWatch-Setup-v0.2.0.exe` por um tema claro moderno estilo Windows 11.
- **Decisões Técnicas / Ações Realizadas:**
  - `installer/GitWatchSetup.cs`: paleta atualizada para fundo `#F8FAFC`, cabeçalho branco com borda `#E2E8F0`, log `#F1F5F9`, textos escuros de alto contraste e botão primário azul `#0E639C`.
  - Recompilado `GitWatch-Setup-v0.2.0.exe` e substituído o asset na **GitHub Release `v0.2.0`**.
- **Documentação Relacionada:** [doc/29_tema_claro_instalador_setup.md](doc/29_tema_claro_instalador_setup.md)

---

### [2026-12-23] - Marco 30: Suporte a Pull Requests com Merge e Menu de Contexto (Botão Direito)
- **Status / Objetivo / Motivação:** Resolver a limitação em que Pull Requests abertos no GitHub apareciam apenas como commits soltos de branch remota na timeline, impedindo o usuário de identificá-los, dar merge na `main` ou sincronizar o repositório local direto pelo GitWatch.
- **Decisões Técnicas / Ações Realizadas:**
  - `git_service.py` e `account_service.py`: adicionado `parse_github_slug()` (HTTPS/SSH) e integração segura com a API REST do GitHub (`GET /pulls`, `GET /pulls/{n}` + check-runs, `PUT /pulls/{n}/merge`, `PUT /pulls/{n}/update-branch`, `PATCH /pulls/{n}`), com validação estrita anti-*SSRF*/*Path Traversal*.
  - `models.py`, `monitor_service.py` e `api.py`: adicionados `PRMergeRequest`, polling paralelo de PRs abertos, anotação automática na timeline (`_annotate_timeline_with_prs()`), notificações idempotentes de novos PRs, auditoria (`PR_MERGE`, `PR_UPDATE_BRANCH`, `PR_CLOSE`), `git fetch` + `git pull` automático seguro pós-merge (apenas se branch local limpa e igual à base) e 5 rotas protegidas em `/api/repos/{repo_id}/prs`.
  - `PullRequestMenu.jsx`, `PullRequestDrawer.jsx`, `RepoCard.jsx`, `TimelineGraph.jsx`, `App.jsx` e `styles.css`: badge `PR N` na barra de resumo e no card, bloco de PRs abertos no card expandido, badge `#N` nos commits correspondentes na timeline, **menu de contexto com botão direito** (`Merge`, `Squash`, `Rebase`, `Atualizar branch`, `Abrir no GitHub`, `Fechar PR`) e drawer de detalhes sem `dangerouslySetInnerHTML`.
  - `frontend/dist/` recompilado via `npm run build` e validado com `py_compile` + testes unitários.
  - Recompilado `GitWatch-Setup-v0.2.0.exe` (`296.5 KB`) e atualizado o asset e as notas da **GitHub Release `v0.2.0`**.
- **Documentação Relacionada:** [doc/30_suporte_pull_requests_merge_context_menu.md](doc/30_suporte_pull_requests_merge_context_menu.md)

---

### [2026-12-23] - Marco 31: Bump de Versão e Nova Release `v0.2.5`
- **Status / Objetivo / Motivação:** Avançar a numeração da release de `v0.2.0` para **`v0.2.5`** após as melhorias acumuladas (especialmente o suporte completo a Pull Requests do Marco 30), mantendo histórico limpo de versões no GitHub.
- **Decisões Técnicas / Ações Realizadas:**
  - Atualizada a versão para **`0.2.5`** em `backend/core/config.py`, `backend/desktop/GitWatchLauncher.cs`, `frontend/src/components/SettingsDrawer.jsx`, `installer/build_installer.ps1`, `installer/GitWatchSetup.cs` e `README.md`.
  - Recompilados `frontend/dist/`, `GitWatch.exe` e `installer/dist/GitWatch-Setup-v0.2.5.exe`.
  - Criada a tag `v0.2.5`, enviado push para `origin/main` e publicada a **GitHub Release `v0.2.5`** como *latest*.
- **Documentação Relacionada:** [doc/31_bump_versao_e_release_v025.md](doc/31_bump_versao_e_release_v025.md)
