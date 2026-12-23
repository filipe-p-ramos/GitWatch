# GitWatch

Aplicativo desktop **portable para Windows** que monitora vários repositórios Git simultaneamente em tempo real — inspirado no painel *Source Control + Git Graph* do Antigravity IDE, com um **Modo Barra** flutuante estilo *Task Bar Hero*, ícone na bandeja do sistema (perto do relógio) e notificações nativas do Windows.

---

## Como Iniciar

Dê um duplo clique em **`GitWatch.exe`** *(com o ícone oficial, sem janela preta de console)* ou, na primeira execução após clonar do GitHub, em:

```text
iniciar.bat
```

Na primeira execução, o `iniciar.bat` prepara o ambiente, recompila a interface se necessário e gera automaticamente o **`GitWatch.exe`** local (~29 KB, ignorado pelo `.gitignore`) usando o compilador nativo do Windows. Nos próximos usos, basta abrir pelo **`GitWatch.exe`** — se você fizer um `git pull` com alterações no frontend, ele próprio aciona o rebuild automático.

---

## Recursos Principais

- **Painel Multi-Repositório e Importação do GitHub:** Adicione uma pasta raiz (ex.: `C:\Projetos`) para descoberta automática ou clique em **GitHub** na barra de resumo para buscar e clonar repositórios diretamente da sua conta (públicos ou privados) escolhendo onde salvar no computador.
- **Timeline Unificada em Tempo Real:** Veja pushes e commits de todos os projetos em ordem cronológica, com filtro por repositório e destaque pulsante para commits novos no GitHub ainda não baixados.
- **Ações Diretas de Git:** `Fetch All`, `Pull All`, `Fetch`, `Pull`, `Push`, `Stage/Unstage`, `Commit` (`Ctrl+Enter`), `Commit & Push`, botão **Generate** (IA) e visualizador de `diff` colorido.
- **Login Obrigatório e Tokens Locais no `.env`:** O aplicativo sempre inicia deslogado solicitando login na tela de entrada (sem fallback silencioso para o Git Credential Manager). Tanto o token do GitHub (`GITWATCH_GITHUB_TOKEN`) quanto as chaves de IA podem ser salvos localmente no arquivo `.env`, que é bloqueado pelo `.gitignore` e nunca vai para o GitHub.
- **Commit por IA com Chave Local em `.env`:** Na aba **IA**, configure **Google Gemini**, **Groq**, **OpenAI** ou **Ollama** local. Sua chave de IA é salva automaticamente no arquivo local `.env` (ignorado pelo `.gitignore`, nunca enviado ao GitHub).
- **Suporte Multi-Monitor:** Arraste livremente o painel ou a barra entre quaisquer monitores conectados (inclusive com resoluções e DPIs diferentes); o GitWatch lembra o monitor escolhido e encaixa na barra de tarefas correspondente.
- **Commit por IA (Chave Própria):** Na aba **IA**, configure **Google Gemini** (plano grátis), **Groq** (plano grátis), **OpenAI** ou **Ollama** (100% local/offline). Arquivos sensíveis (`.env`, `*.key`, `*.pem`, `credentials*`) são omitidos automaticamente antes do envio.
- **Ícone Próprio na Barra de Tarefas:** Identidade própria (`GitWatch.Desktop.App.1`) e ícone `assets/gitwatch.ico` multi-resolução (não exibe o ícone padrão do Python).
- **Modo Barra (Taskbar Overlay):** Clique no ícone de barra inferior no topo da janela para transformar o GitWatch em uma faixa fina sempre no topo, posicionada logo acima ou por cima da barra de tarefas do Windows. Arraste pela alça à esquerda para posicionar onde preferir.
- **Bandeja do Sistema (System Tray) e Fechamento Real:** O botão **`×`** encerra o aplicativo completamente. Para manter o monitoramento silencioso perto do relógio (com selo vermelho indicando novidades no GitHub), clique no ícone de **relógio com seta** na barra superior.
- **Notificações Nativas do Windows (Toast) Configuráveis:** Na aba **Notificações** dentro de Configurações, ative/desative alertas do Windows e avisos internos, escolha quais eventos disparam (novos commits remotos, alterações locais com cooldown anti-spam, erros e confirmações de Pull/Push), som, duração (curta/longa), agrupamento, limite por ciclo, exibição do ícone, teste instantâneo e atalho direto para as configurações do Windows.

---

## Estrutura de Pastas

- `/backend` — Núcleo FastAPI, WebSocket, motor Git assíncrono e integração nativa Windows.
- `/frontend` — Interface React + Vite (build em `frontend/dist`).
- `/data` — Preferências locais (`config.json`) e cache isolado do WebView2.
- `/logs` — Logs de auditoria diários (`gitwatch_AAAA-MM-DD.log`).
- `/doc` — Memoriais técnicos sequenciais de arquitetura.
- `HISTORICO.md` — Diário de marcos e evolução do projeto.
- `iniciar.bat` — Inicializador portable com um clique.

---

## Segurança

- Comunicação local restrita a `127.0.0.1` em porta dinâmica protegida por token efêmero de sessão.
- Execução parametrizada do `git` (sem `shell=True`) para prevenir *Command Injection*.
- Validação de caminhos por `repo_id` interno e `relative_to` para prevenir *Path Traversal*.
- Cabeçalhos HTTP defensivos (CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

---

## Encerrar Completamente

Clique no **`×`** no canto superior direito da janela, use **Sair** no menu do ícone do GitWatch na bandeja do Windows (perto do relógio) ou o botão **Encerrar GitWatch completamente** dentro de **Configurações**.
