# Memorial Técnico 31 — Bump de Versão e Nova Release `v0.2.5`

## Motivação
Após a adição do suporte completo a **Pull Requests com Merge e menu de contexto (botão direito)** (Marco 30), não fazia sentido manter a mesma numeração `v0.2.0` na release publicada. A versão foi avançada para **`v0.2.5`** seguindo o fluxo de versionamento do projeto, criando uma nova tag e uma nova Release dedicada no GitHub.

## Alterações Realizadas
- **`backend/core/config.py`**: `APP_VERSION` atualizado de `0.2.0` para **`0.2.5`**.
- **`backend/desktop/GitWatchLauncher.cs`**: `AssemblyVersion` e `AssemblyFileVersion` atualizados para **`0.2.5.0`** (e `GitWatch.exe` recompilado).
- **`frontend/src/components/SettingsDrawer.jsx`**: fallback visual de versão na aba **Sobre** atualizado para **`0.2.5`** (e `frontend/dist/` recompilado via `npm run build`).
- **`installer/build_installer.ps1`** e **`installer/GitWatchSetup.cs`**: versão padrão e metadados do assembly atualizados para **`0.2.5`**.
- **`README.md`**: link da release atualizado para `v0.2.5` (`GitWatch-Setup-v0.2.5.exe`), destaque para o recurso de **Pull Requests com Merge** e referência `doc/ (01..31)`.
- **Publicação GitHub:**
  - Commit e push da atualização na branch `main`.
  - Tag `v0.2.5` criada e enviada ao repositório remoto.
  - Gerado `installer/dist/GitWatch-Setup-v0.2.5.exe` e publicada a nova **GitHub Release `v0.2.5`** como *latest*.
