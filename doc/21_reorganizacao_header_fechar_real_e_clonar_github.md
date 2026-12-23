# Memorial Técnico — Marco 21: Reorganização da Barra Superior, Fechamento Real e Importação de Repositórios do GitHub

## 1. Objetivo e Motivação
1. **Ordem da `TitleBar`:** O usuário solicitou que a conta (`@usuario`) aparecesse **antes** do botão **`Barra`** (`GitWatch` → `@usuario` → `Barra`).
2. **Despoluição da barra superior:** Remover botões redundantes do header:
   - `Deslogar` (já disponível ao clicar em `@usuario` → aba **Conta**).
   - `Pasta` (movido para a barrinha de resumo, junto de `Fetch`).
   - `Fetch` (já existente na barrinha de resumo).
3. **Fechar de verdade vs. Minimizar para o relógio:** Anteriormente o botão `×` minimizava o GitWatch para a bandeja do sistema (*system tray*). Agora há dois botões distintos e claros: ícone de **relógio com seta (`ClockArrowDown`)** para minimizar para a bandeja e **`×`** para encerrar completamente o aplicativo.
4. **Reorganização da `summary-bar`:** Botão **`Pasta`** movido do cabeçalho `REPOSITÓRIOS (N)` para a barra de resumo (`Remoto em dia` / `X alterado(s)` / `Pasta` / `GitHub` / `Fetch`).
5. **Importar/Clonar do GitHub:** Permitir iniciar um repositório diretamente da conta GitHub autenticada (ou via URL HTTPS), escolhendo a pasta de destino no computador e o modo de monitoramento pós-clone.

## 2. Alterações no Backend
- **`backend/services/account_service.py`**:
  - Adicionado `list_github_repos_sync(query, per_page=100)` consultando `GET https://api.github.com/user/repos?affiliation=owner,collaborator,organization_member&sort=updated&direction=desc&per_page=100` usando exclusivamente o token em memória da sessão.
- **`backend/services/git_service.py`**:
  - Adicionado `validate_github_clone_url()` com validação estrita via `urlparse` e regex `^[A-Za-z0-9._-]+$` (aceita apenas `https://github.com/<owner>/<repo>[.git]`, sem credenciais embutidas, query string, fragmentos, flags `-` ou `..`).
  - Adicionado `clone_github_repo()` assíncrono usando `_build_git_env(use_auth=True)` (autenticação via `GIT_CONFIG_*` em memória, sem gravar token em `.git/config`), `--` antes dos argumentos posicionais (prevenção de *Argument Injection*), verificação anti-*Path Traversal* (`target_dir.relative_to(dest_resolved)`) e bloqueio de sobrescrita se a pasta destino já existir.
- **`backend/schemas/models.py`**:
  - Adicionado `GithubCloneRequest` validando `clone_url`, `destination_dir`, `folder_name` (opcional) e `monitor_mode` (`"repo" | "parent" | "none"`).
- **`backend/services/monitor_service.py`**:
  - Adicionados `action_list_github_repos()` (enriquece cada item com `already_monitored` comparando `remote_url` local), `_is_path_already_watched()` e `action_clone_github_repo()` (clona, grava log de auditoria `GITHUB_CLONE`, adiciona ou rescaneia sem duplicar `watched_folders` e emite toast).
- **`backend/routes/api.py`**:
  - Adicionadas rotas protegidas (exigem token de sessão + login ativo):
    - `GET /api/github/repos`
    - `POST /api/github/pick-destination`
    - `POST /api/github/clone`
- **`backend/launcher.py`**:
  - Atualizado `_on_closing()` para encerrar o GitWatch de fato (limpando segredos em memória, registrando log `EXIT`, parando o ícone da bandeja e sinalizando encerramento ao `uvicorn`), sem deadlock no `destroy()` do WebView2.

## 3. Alterações no Frontend
- **`frontend/src/components/TitleBar.jsx`**:
  - Nova ordem limpa: **`● GitWatch`** → **`@usuario`** → **`Barra`** → *(área arrastável)* → **`Configurações`** → `|` → **`—` (Minimizar)** → **`ClockArrowDown` (Minimizar para o relógio)** → **`×` (Fechar GitWatch)**.
  - Removidos do header: `Fetch`, `Pasta` e `Deslogar`.
- **`frontend/src/components/CloneGithubDrawer.jsx`** (novo):
  - Lista repositórios públicos e privados da conta autenticada com busca em tempo real, indicador de visibilidade (público/privado), badge **Local** quando já monitorado, branch padrão, linguagem e última atualização.
  - Campo opcional para colar URL HTTPS do GitHub manualmente.
  - Seletor nativo da pasta destino com prévia do caminho final (`destino\nome-do-repo`) e seleção de monitoramento pós-clone (`Monitorar este repositório`, `Monitorar pasta destino inteira` ou `Não monitorar agora`).
- **`frontend/src/App.jsx`**:
  - Subiu o botão **`Pasta`** para `.summary-btns` ao lado do novo botão **`GitHub`** e de **`Fetch`**.
  - Limpou `.section-header` de `REPOSITÓRIOS (N)` e adicionou ação **`Importar do GitHub`** no estado vazio (`empty-state`).
  - Conectou `onQuit={handleQuit}` ao botão `×` da `TitleBar` e integrou o `CloneGithubDrawer`.
- **`frontend/src/components/SettingsDrawer.jsx`**:
  - Atualizada a descrição do card **Encerrar Aplicativo** na aba **Geral** refletindo que o **`X`** fecha completamente e o ícone de **relógio com seta** recolhe para a bandeja.
- **`frontend/src/styles.css`**:
  - Ajustada `.user-pill` (`max-width: 155px`), quebra flexível segura em `.summary-bar` e estilos completos do `CloneGithubDrawer`.

## 4. Validação
- `py_compile` aprovado em todos os arquivos Python modificados.
- Testes automatizados aprovados: validação de `validate_github_clone_url()` (aceitando URLs válidas e bloqueando `file://`, `ext::`, `ssh://`, credenciais, host externo, traversal, query e flags), validação Pydantic de `GithubCloneRequest` e confirmação das 3 novas rotas no schema OpenAPI.
- `npm run build` concluído com sucesso (`frontend/dist/` atualizado em `1.83s`).
