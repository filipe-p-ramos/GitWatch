# Memorial Técnico — Marco 29: Tema Claro no Instalador `GitWatch-Setup`

## 1. Objetivo e Motivação
Após testar o instalador gráfico `GitWatch-Setup-v0.2.0.exe`, o usuário solicitou alterar o visual do instalador do tema escuro para um **tema claro** mais limpo e familiar no Windows.

## 2. Alterações Realizadas
- **`installer/GitWatchSetup.cs`**:
  - Aplicada paleta clara moderna (estilo Windows 11):
    - Fundo principal: `#F8FAFC` (`248, 250, 252`)
    - Cabeçalho: `#FFFFFF` com divisória sutil `#E2E8F0` (`226, 232, 240`)
    - Texto principal: `#0F172A` (`15, 23, 42`) e subtítulos `#475569` (`71, 85, 105`)
    - Campos de entrada e botões secundários: `#FFFFFF` com borda `#CBD5E1` (`203, 213, 225`)
    - Caixa de log: `#F1F5F9` (`241, 245, 249`) com texto `#334155`
    - Botão primário (**Instalar**): azul `#0E639C` com texto branco.
- **Recompilação e publicação:**
  - `installer/build_installer.ps1` executado para gerar o novo `installer/dist/GitWatch-Setup-v0.2.0.exe`.
  - Asset da **GitHub Release `v0.2.0`** substituído pelo novo instalador em tema claro.
