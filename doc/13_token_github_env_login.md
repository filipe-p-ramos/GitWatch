# Memorial Técnico 13 — Token GitHub Salvo Localmente no `.env` com Login Explícito

**Data:** 2026-12-21  
**Marco:** 13  
**Escopo:** Permitir salvar o Personal Access Token (PAT) do GitHub localmente no arquivo `.env` (`GITWATCH_GITHUB_TOKEN`, ignorado pelo `.gitignore`), mantendo o aplicativo sempre deslogado na inicialização (exigindo clique explícito para autenticar) e atualizando todos os textos da tela de login e configurações.

---

## 1. Motivação

Na tela de login (`LoginScreen.jsx`) e na aba **Conta** (`SettingsDrawer.jsx`), o texto ainda informava que o token ficava apenas na memória RAM, obrigando o usuário a colar o token toda vez que abria o aplicativo.

---

## 2. Alterações Realizadas

- **`backend/services/account_service.py`:** Adicionado suporte a `GITWATCH_GITHUB_TOKEN` (com fallback `GITHUB_TOKEN`) no `.env` local via `get_env_secret()` / `set_env_secret()` / `delete_env_secret()`. Adicionadas `login_with_saved_token()` e `remove_saved_github_token()`, sem jamais expor o token bruto ao frontend (apenas `has_saved_token` e `saved_token_masked`).
- **`backend/schemas/models.py`, `backend/services/monitor_service.py` e `backend/routes/api.py`:** Suporte a `use_saved`, `save_to_env` e `remove_saved_token` no login/logout, além da rota `POST /api/account/remove-saved-token`.
- **`frontend/src/components/LoginScreen.jsx`:** Removidos todos os textos que falavam em memória RAM; adicionada opção **"Salvar token localmente no arquivo `.env`"** (marcada por padrão), botão **"Entrar com token salvo (`••••xxxx`)"** quando já houver token no `.env` e lixeira para esquecê-lo.
- **`frontend/src/components/SettingsDrawer.jsx` e `frontend/src/App.jsx`:** Atualizados textos da aba **Conta** e adicionada opção opcional para apagar também o token do `.env` ao deslogar.
