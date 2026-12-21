# Memorial Técnico 15 — Redesign da Tela de Login em Duas Etapas com Conta Salva

**Data:** 2026-12-21  
**Marco:** 15  
**Escopo:** Melhorar a experiência da tela de login dividindo-a em duas telas limpas: seleção rápida da conta salva (exibindo avatar, nome completo e `@login` obtidos do token no `.env`) com botões **Entrar** e **Entrar com outra conta**, e tela separada para informar um novo Personal Access Token (PAT).

---

## 1. Motivação

Exibir simultaneamente o botão de token salvo e o campo de preenchimento de outro token poluía visualmente a tela inicial e não mostrava claramente qual conta do GitHub seria aberta.

---

## 2. Alterações Realizadas

- **`backend/services/account_service.py` e `backend/services/monitor_service.py`:** Adicionado armazenamento dos metadados de exibição (`GITWATCH_GITHUB_LOGIN`, `GITWATCH_GITHUB_NAME`, `GITWATCH_GITHUB_AVATAR`) no arquivo local `.env` (ignorado pelo `.gitignore`). Adicionada `warm_saved_profile_sync()` executada em background no boot para preencher automaticamente nome/login/avatar de tokens já salvos antes desta atualização, sem iniciar sessão.
- **`frontend/src/components/LoginScreen.jsx` e `frontend/src/styles.css`:** Tela dividida em dois estados claros:
  - **Conta salva:** Card com avatar, nome completo, `@login`, ícone de esquecer conta, botão principal **Entrar** e botão secundário **Entrar com outra conta**.
  - **Nova conta:** Formulário limpo de token com botão **← Voltar**, checkbox **Lembrar esta conta neste computador (`.env` local)**, botão **Entrar** e atalho para gerar novo token no GitHub.
  - Sincronização segura via `prevHasSavedRef` quando o snapshot inicial chega via WebSocket.
