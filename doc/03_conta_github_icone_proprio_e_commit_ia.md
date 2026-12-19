# Memorial Técnico 03 — Troca de Conta GitHub, Ícone Próprio e Commit por IA

**Data:** 2026-12-18  
**Marco:** 03  
**Escopo:** Adição de gestão segura de conta GitHub (login/logout), correção do ícone da barra de tarefas do Windows (removendo o ícone padrão do Python) e geração automática de mensagens de commit via IA com filtro de privacidade.

---

## 1. Motivação

1. **Compartilhamento / Troca de conta:** Permitir logar, trocar de conta e deslogar facilmente no próprio app (sem deixar tokens salvos em arquivos texto dentro da pasta portable).
2. **Identidade visual na barra de tarefas:** Substituir o ícone padrão do `pythonw.exe` pelo ícone próprio do **GitWatch**.
3. **Commit assistido por IA (`Generate`):** Inspirado no botão *Generate* do Antigravity IDE, permitir gerar mensagens *Conventional Commits* lendo o `git diff` com chave própria de cada usuário (incluindo opções gratuitas como **Google Gemini**, **Groq** e **Ollama** local).

## 2. Decisões Técnicas

### A. Cofre Nativo do Windows (`backend/core/vault.py`)
- Implementação direta via `ctypes` sobre `advapi32.dll` (`CredWriteW`, `CredReadW`, `CredDeleteW`) no **Windows Credential Manager**, zero dependências extras.
- Armazena `GitWatch:github_token` e `GitWatch:ai_key_<provider>` criptografados pelo Windows; a UI recebe apenas indicador `configured` e os 4 últimos caracteres mascarados.

### B. Conta GitHub (`backend/services/account_service.py`)
- Valida o Personal Access Token (PAT) via `GET https://api.github.com/user`.
- Ao executar `git fetch/pull/push`, o token ativo é injetado apenas em memória pelas variáveis de ambiente `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0` (`http.https://github.com/.extraheader`) e `GIT_CONFIG_VALUE_0` — **nunca** em argumentos de linha de comando nem no `.git/config`.
- No logout, apaga a credencial do cofre e oferece opção explícita de limpar também o cache do Git Credential Manager (`git credential reject`).

### C. Ícone Próprio na Barra de Tarefas (`win32_utils.py` + `tray.py` + `launcher.py`)
- Geração automática de `assets/gitwatch.ico` multi-resolução (`16px` a `256px`).
- Definição de `SetCurrentProcessExplicitAppUserModelID("GitWatch.Desktop.App.1")` antes da criação da janela para desagrupar do `pythonw.exe`.
- Aplicação via `WM_SETICON` (`ICON_SMALL` e `ICON_BIG`) na janela Win32 e parâmetro `icon=ico_path` no `webview.start`.

### D. Commit por IA (`backend/services/ai_service.py`)
- Suporte a **Google Gemini** (`gemini-2.5-flash` — nível gratuito via Google AI Studio), **Groq** (`llama-3.3-70b-versatile` — nível gratuito), **OpenAI** (`gpt-4o-mini`) e **Ollama** (local/offline, restrito por validação a `localhost`/`127.0.0.1`).
- **Filtro de privacidade automático:** omite `.env`, `*.key`, `*.pem`, `*.pfx`, `id_rsa*`, `*credentials*` e `*secret*` antes de enviar o diff para provedores em nuvem.
