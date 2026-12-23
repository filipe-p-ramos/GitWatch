<div align="center">

<img src="assets/gitwatch_toast.png" alt="GitWatch" width="72" />

# GitWatch

**Monitor Git multi-repositório portable para Windows — leve, em tempo real e com tema escuro estilo IDE.**

Acompanhe vários projetos lado a lado, visualize a timeline unificada de commits, clone direto do GitHub, gere mensagens de commit com IA e receba notificações nativas do Windows — tudo em uma janela compacta ou encaixado sobre a barra de tarefas.

![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?logo=react&logoColor=black)

</div>

---

## Capturas de Tela

<p align="center">
  <img src="assets/screenshots/painel-principal.png" alt="Painel principal e timeline em tempo real do GitWatch" width="380" />
  &nbsp;&nbsp;
  <img src="assets/screenshots/notificacoes.png" alt="Aba de configurações de notificações do GitWatch" width="380" />
</p>

<p align="center"><sub><em>Projetos privados exibidos no painel foram borrados apenas para demonstração.</em></sub></p>

---

## Como Iniciar

### Opção 1 — Instalador oficial (Recomendado)

1. Baixe **`GitWatch-Setup-v0.2.5.exe`** na página de [**Releases**](https://github.com/filipe-p-ramos/GitWatch/releases/tag/v0.2.5).
2. Execute o instalador, escolha a pasta (padrão: `%LOCALAPPDATA%\Programs\GitWatch` — **não requer administrador**) e clique em **Instalar**.
3. Ele extrai o app já com a interface compilada (**não precisa de Node.js**), cria o ambiente Python (`.venv`), instala as dependências e cria os atalhos na **Área de Trabalho** e no **Menu Iniciar**.

### Opção 2 — Clonar do GitHub (Desenvolvedores)

Por segurança e transparência, **não versionamos binários `.exe` pré-compilados** na árvore do Git. Após clonar, dê duplo clique em:

```text
iniciar.bat
```

Na primeira execução, o `iniciar.bat`:
1. Cria o ambiente virtual Python (`.venv`) e instala as dependências.
2. Instala e compila a interface React/Vite (`frontend/dist/`).
3. Gera automaticamente o inicializador local **`GitWatch.exe`** (~29 KB, com o ícone oficial embutido) usando o compilador nativo do Windows (`csc.exe`, já incluso no Windows 10/11).

Nos próximos usos, basta dar duplo clique em **`GitWatch.exe`** — ele abre instantaneamente **sem janela preta de console**.

### Pré-requisitos

- **Windows 10 ou 11**
- **Git** instalado no PATH
- **Python 3.11+**
- **Node.js** *(necessário apenas na Opção 2, para compilar o frontend localmente)*

---

## Recursos Principais

- **Painel Multi-Repositório:** Adicione uma pasta raiz e o GitWatch descobre todos os projetos Git automaticamente — ou gerencie e **remova/restaure repositórios individuais** com 1 clique pelo botão **Excluir** (sem apagar nenhum arquivo do computador).
- **Pull Requests com Merge e Menu de Botão Direito:** Visualize PRs abertos no resumo, no card do repositório e na timeline (`#N`), inspecione status de conflito e checks de CI e faça **Merge**, **Squash & Merge**, **Rebase & Merge** (com `fetch` + `pull` automático seguro), atualize a branch ou feche o PR direto pelo GitWatch.
- **Importação Direta do GitHub:** Clique em **GitHub** na barra de resumo para buscar repositórios públicos e privados da sua conta (ou colar uma URL HTTPS), escolher onde salvar no computador e começar a monitorar imediatamente.
- **Timeline Unificada em Tempo Real:** Acompanhe commits e atualizações remotas de todos os projetos em ordem cronológica, com filtro por repositório e alerta visual pulsante para novidades.
- **Ações Rápidas de Git:** Indicadores compactos clicáveis (`↓` *Pull All*, `●` alterados, `↑` *Push All*, `✓` remoto em dia), `Fetch`, `Pull`, `Push`, `Stage/Unstage`, `Commit` (`Ctrl+Enter`), `Commit & Push` e visualizador de `diff` colorido.
- **Commit por IA (Chave Própria):** Suporte a **Google Gemini**, **Groq**, **OpenAI** ou **Ollama** (100% local/offline) com listagem dinâmica de modelos. Arquivos sensíveis (`.env`, `*.key`, `*.pem`, etc.) são omitidos automaticamente antes do envio.
- **Modo Barra (Taskbar Overlay):** Clique em **Barra** no topo para recolher o GitWatch em uma faixa fina sempre visível sobre a barra de tarefas do Windows, com suporte a **múltiplos monitores**, arraste livre, redimensionamento e trava de posição.
- **Bandeja do Sistema e Fechamento Real:** O botão **`×`** encerra o aplicativo completamente. Para continuar monitorando perto do relógio, clique no ícone de **relógio com seta** na barra superior.
- **Notificações Nativas Configuráveis:** Aba dedicada com controle de avisos do Windows e internos, seleção de eventos (commits remotos, alterações locais com cooldown anti-spam, erros e confirmações de Pull/Push), som, duração, agrupamento, limite por ciclo, botão de teste e atalho direto para as configurações do Windows.

---

## Configuração Local (`.env`)

Todas as credenciais são **estritamente locais** e protegidas pelo `.gitignore` — **nunca** são enviadas ao GitHub. Você pode configurá-las direto pela interface do GitWatch ou consultar o modelo [`.env.example`](.env.example):

```env
GITWATCH_GITHUB_TOKEN=
GITWATCH_AI_KEY_GEMINI=
GITWATCH_AI_KEY_GROQ=
GITWATCH_AI_KEY_OPENAI=
```

O aplicativo sempre inicia na tela de login solicitando confirmação explícita (sem reaproveitar silenciosamente credenciais do Git Credential Manager).

---

## Segurança

- Comunicação local restrita a `127.0.0.1` em porta dinâmica protegida por token efêmero de sessão.
- Execução parametrizada do `git` (sem `shell=True`) e uso de `--` contra *Command Injection* e *Argument Injection*.
- Validação estrita de URLs HTTPS do GitHub (`validate_github_clone_url`) e checagens `relative_to` contra *Path Traversal*.
- Token GitHub injetado apenas em memória via `GIT_CONFIG_*` (não é gravado em URLs nem em `.git/config`).
- Validação de entrada com **Pydantic** e cabeçalhos HTTP defensivos (`CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

---

## Estrutura de Pastas

```text
GitWatch/
├── backend/        # Núcleo FastAPI, WebSocket, motor Git assíncrono e integração Windows
├── frontend/       # Interface React + Vite (build gerado em frontend/dist/)
├── assets/         # Ícones oficiais e capturas de tela da documentação
├── doc/            # Memoriais técnicos sequenciais de arquitetura (01..31)
├── data/           # Preferências locais (ignorado pelo Git)
├── logs/           # Auditoria diária local (ignorado pelo Git)
├── .env.example    # Modelo vazio das variáveis locais
├── HISTORICO.md    # Diário de evolução técnica por marco
├── iniciar.bat     # Setup, rebuild automático e geração local do GitWatch.exe
└── requirements.txt
```

---

## Encerrar Completamente

Clique no **`×`** no canto superior direito da janela, use **Sair** no menu do ícone do GitWatch na bandeja do Windows ou clique em **Encerrar GitWatch completamente** dentro de **Configurações → Geral**.

---

## Histórico e Documentação

Todas as decisões de engenharia estão registradas em ordem cronológica em [`HISTORICO.md`](HISTORICO.md) e na pasta [`doc/`](doc/).
