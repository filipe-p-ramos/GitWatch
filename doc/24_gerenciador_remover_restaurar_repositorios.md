# Memorial Técnico — Marco 24: Gerenciador Fácil para Remover e Restaurar Repositórios

## 1. Objetivo e Motivação
Anteriormente, só era possível remover **pastas raiz inteiras** lá dentro de **Configurações → Geral**. Se o usuário monitorava uma pasta pai com vários projetos (ex.: `Actum_FNC`, `Actum_HOME`, `Actum_PRO`, `Actum_TI` e `GitWatch`), não conseguia remover apenas um deles (como o `GitWatch`) sem perder todos os outros. Além disso, o usuário pediu um botão de fácil acesso direto na barra superior de resumo (ao lado de **Pasta**, **GitHub** e **Fetch**).

## 2. Alterações no Backend
- **`backend/core/config.py`**: Adicionada chave `ignored_repos: []` em `DEFAULT_CONFIG` para persistir repositórios ocultados individualmente dentro de pastas pai monitoradas.
- **`backend/schemas/models.py`**: Adicionado `IgnoredRepoRestoreRequest` com validação Pydantic contra valores vazios e *null bytes*.
- **`backend/services/monitor_service.py`**:
  - `_discover_all()` passa a ignorar repositórios cujo caminho normalizado conste em `ignored_repos`.
  - Adicionado `action_remove_repo(repo_id)`:
    - Se o repositório foi adicionado **diretamente** em `watched_folders`, remove a entrada de `watched_folders`.
    - Se foi descoberto dentro de uma **pasta pai**, adiciona apenas o caminho desse repositório em `ignored_repos`, preservando todos os demais projetos da pasta pai.
    - Nunca apaga arquivos ou pastas do computador.
  - Adicionado `action_restore_ignored_repo(raw_path)` para voltar a monitorar qualquer repositório ocultado com 1 clique.
  - `add_folder()` e `action_clone_github_repo()` restauram automaticamente um repositório caso ele seja explicitamente readicionado ou clonado novamente.
- **`backend/routes/api.py`**: Adicionadas rotas autenticadas `POST /api/repos/{repo_id}/remove` e `POST /api/repos/restore`.

## 3. Alterações no Frontend
- **`frontend/src/components/ManageReposDrawer.jsx`** (novo):
  - Aviso claro de que remover apenas tira do GitWatch sem apagar nada do disco.
  - Lista de **Repositórios na lista** com botão individual de lixeira (`1 clique`).
  - Seção **Ocultados da lista** (exibida quando houver itens em `ignored_repos`) com botão **Restaurar**.
  - Seção **Pastas raiz monitoradas** com atalho para adicionar ou remover pastas inteiras.
- **`frontend/src/App.jsx`**:
  - Adicionado botão de lixeira (`.manage-icon-btn`) na barra de resumo ao lado de **Pasta**, **GitHub** e **Fetch**.
  - Conectados `handleRemoveRepo` e `handleRestoreRepo`, limpando automaticamente o foco/filtro da timeline se o repositório removido estiver selecionado.
- **`frontend/src/styles.css`**:
  - Estilos para `.manage-icon-btn`, `.manage-info-banner`, `.manage-list`, `.manage-row` e `.manage-branch-tag`.

## 4. Validação
- `py_compile` aprovado em todos os módulos backend alterados.
- Verificação OpenAPI e Pydantic aprovadas (`MANAGE_REPOS_BACKEND_OK`).
- `npm run build` concluído com sucesso (`frontend/dist/` atualizado com os novos estilos).
