# Memorial Técnico 12 — Persistência Local de Chaves de IA em `.env` (Ignorado pelo Git)

**Data:** 2026-12-21  
**Marco:** 12  
**Escopo:** Persistir localmente as chaves de API dos provedores de IA (Gemini, Groq, OpenAI) em um arquivo `.env` na raiz do projeto — protegido pelo `.gitignore` para jamais ir ao GitHub — mantendo o login do GitHub estritamente efêmero em memória RAM.

---

## 1. Motivação

Manter também as chaves de IA apenas em RAM obrigava o usuário a colar sua API Key a cada abertura do aplicativo. A separação correta de responsabilidades é:
- **Login GitHub (PAT):** sempre efêmero em memória RAM (o aplicativo inicia deslogado a cada execução).
- **Chave de API da IA:** persistida localmente em `.env` (fora do controle de versão via `.gitignore`), permitindo uso contínuo na máquina sem expor segredos ao compartilhar o repositório no GitHub.

---

## 2. Alterações Realizadas

- **`backend/core/vault.py`:** Adicionadas funções atômicas `get_env_secret()`, `set_env_secret()` e `delete_env_secret()` operando sobre `.env` na raiz (`BASE_DIR / ".env"`). `clear_all_secrets()` continua limpando apenas a sessão de login em RAM e eventuais credenciais legadas no Windows Credential Manager, sem apagar o `.env`.
- **`backend/services/ai_service.py`:** Mapeadas as chaves `GITWATCH_AI_KEY_GEMINI` (com fallback `GEMINI_API_KEY`/`GOOGLE_API_KEY`), `GITWATCH_AI_KEY_GROQ` (`GROQ_API_KEY`) e `GITWATCH_AI_KEY_OPENAI` (`OPENAI_API_KEY`) para leitura/gravação no `.env`.
- **`backend/services/monitor_service.py`:** `get_snapshot()` oculta status/máscara da chave enquanto `authenticated == False` e registra eventos de gravação/remoção no `.env`.
- **`frontend/src/components/SettingsDrawer.jsx`:** Atualizada a mensagem da aba **IA** informando que a chave é gravada localmente no `.env` ignorado pelo `.gitignore`.
