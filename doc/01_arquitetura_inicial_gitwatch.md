# Memorial Técnico 01 — Arquitetura Inicial Portable do GitWatch

**Data:** 2026-12-18  
**Marco:** 01  
**Escopo:** Criação da aplicação desktop Windows portable **GitWatch** para monitoramento multi-repositório em tempo real com interface inspirada no painel Source Control + Git Graph e widget flutuante estilo *Task Bar Hero*.

---

## 1. Motivação e Requisitos

- O GitHub Desktop exige navegação individual entre repositórios, dificultando acompanhar múltiplos projetos simultaneamente (ex.: uma pasta com 4 projetos).
- O usuário solicitou um **programa real de Windows** (não uma aba de navegador), **portable** (sem instalador, localizado na própria pasta raiz do projeto `GitWatch`), com:
  - Visual escuro compacto empilhando todos os repositórios da pasta + grafo/timeline em tempo real (referência: painel Source Control do Antigravity IDE).
  - **Modo Barra (Taskbar Overlay)** inspirado em *TBH: Task Bar Hero*: faixa horizontal fina, sem bordas e *always-on-top*, pousada sobre ou logo acima da barra inferior do Windows.
  - **Bandeja do Sistema (System Tray)** perto do relógio com badge numérico dinâmico.
  - **Notificações nativas do Windows (Toast)** ao detectar novos commits no remoto.
  - Ações diretas: `Fetch`, `Pull`, `Push`, `Stage/Unstage`, `Commit` e `Commit & Push`, além de visualização de `diff`.

## 2. Decisões de Arquitetura

- **Shell Desktop (`pywebview` + Microsoft Edge WebView2):**
  - WebView2 `159.x` já presente no Windows 10/11 — zero bloatware de Electron e sem necessidade de instalar Rust/Cargo ou .NET SDK.
  - Janela `frameless=True` com barra de título customizada em tema escuro, alternando sem recarregar o processo entre:
    - **Painel Completo** (`440x820`, reposicionável, estilo sidebar IDE).
    - **Modo Barra** (altura `42px`, largura dinâmica proporcional ao número de projetos, `on_top=True`).
- **Backend Local Modular (`/backend` — FastAPI + Uvicorn + WebSockets):**
  - Executa em `127.0.0.1` com **porta efêmera dinâmica** (zero conflito de porta).
  - Streaming em tempo real via **WebSocket** com reconexão automática exponencial.
  - Motor Git 100% assíncrono (`asyncio.create_subprocess_exec`) com `CREATE_NO_WINDOW` (sem janelas pretas piscando) e `GIT_TERMINAL_PROMPT=0` (sem travamentos esperando senha).
  - Watcher local via `watchfiles` com *debounce* de 900ms para detectar edições salvas instantaneamente.
  - Polling periódico de `git fetch` em background (padrão 45s, configurável e pausável).
- **Frontend Modular (`/frontend` — React 18 + Vite):**
  - Compilado estaticamente para `frontend/dist`.
  - Componentes isolados: `TitleBar`, `RepoCard`, `TimelineGraph`, `TaskbarBar`, `DiffDrawer`, `SettingsDrawer`.
- **Integração Windows (`/backend/desktop/`):**
  - `win32_utils.py`: cálculo real de área útil e barra de tarefas (`SPI_GETWORKAREA` e `Shell_TrayWnd`), `HWND_TOPMOST` e mutex de instância única (`CreateMutexW`).
  - `tray.py`: ícone gerado dinamicamente com Pillow (selo vermelho com número de repositórios com novidade ou ponto âmbar para alterações locais).
  - `notifications.py`: notificações Toast nativas via `winotify` com deduplicação idempotente (`_notified_hashes`).

## 3. Segurança (Security by Design)

1. **Prevenção de Command Injection:** Todos os comandos `git` utilizam lista parametrizada de argumentos (`create_subprocess_exec`), jamais `shell=True`.
2. **Prevenção de Path Traversal e Argument Injection:** O cliente jamais envia caminhos livres de repositório — toda rota resolve `repo_id` em um registro interno confiável. Caminhos relativos para `stage`/`diff` são validados com `relative_to(repo_root)` e separados por `--`.
3. **Autenticação Local (Token Efêmero):** Cada inicialização gera `secrets.token_urlsafe(32)` injetado somente no `index.html` servido pelo loopback e exigido via `X-GitWatch-Token` (e query param no WebSocket) com `hmac.compare_digest`.
4. **Credenciais do GitHub:** Reaproveita nativamente o **Git Credential Manager / SSH** já configurado no Windows; nenhum token/PAT é salvo em texto puro no projeto.
5. **Cabeçalhos OWASP & Auditoria:** CSP restritivo, `nosniff`, `DENY`, `no-referrer`, sanitização contra *Log Injection* e trilha de auditoria persistente em `/logs/gitwatch_YYYY-MM-DD.log`.

## 4. Estrutura de Pastas

```text
GitWatch/
├── backend/
│   ├── core/          # config, security, audit
│   ├── desktop/       # win32_utils, tray, notifications
│   ├── routes/        # api.py (REST + WebSocket)
│   ├── schemas/       # modelos Pydantic v2
│   ├── services/      # git_service, monitor_service, ws_manager
│   ├── app.py         # factory FastAPI
│   └── launcher.py    # entrypoint desktop portable
├── frontend/          # React + Vite (build em dist/)
├── data/              # config.json e cache local WebView2
├── doc/               # memoriais técnicos sequenciais (01_...)
├── logs/              # logs de auditoria diários
├── iniciar.bat        # inicializador silencioso 1-clique
├── HISTORICO.md
├── README.md
└── requirements.txt
```
