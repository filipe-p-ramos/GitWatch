# Memorial Técnico — Marco 23: Inicializador Nativo `GitWatch.exe` com Ícone Próprio

## 1. Objetivo e Motivação
O usuário desejava abrir o **GitWatch** por um executável com aparência nativa (com o ícone oficial do app, sem o visual de arquivo `.bat` e sem piscar janela preta de console), mantendo o repositório público leve, auditável e sem binários compilados versionados no Git.

## 2. Decisões Técnicas e Arquitetura
- **Nativo e zero dependências (`csc.exe` do Windows):**
  - Em vez de empacotar tudo com PyInstaller (~40 MB e maior chance de falso positivo) ou usar scripts `.vbs` (frequentemente bloqueados por políticas de segurança), foi escrito um launcher mínimo em C# (`backend/desktop/GitWatchLauncher.cs`) compilado pelo compilador `.NET Framework 4` já presente no Windows (`csc.exe`, `/target:winexe /optimize+ /win32icon:assets\gitwatch.ico`).
- **Resultado:** binário local de apenas **29 KB** (`GitWatch.exe`) com o ícone oficial embutido e metadados `GitWatch v0.2.0.0`.
- **Arranque inteligente e instantâneo:**
  - Descobre a raiz do projeto dinamicamente (`AppDomain.CurrentDomain.BaseDirectory`) — **zero caminhos absolutos pessoais** dentro do executável.
  - Quando `.venv\Scripts\pythonw.exe`, `backend\launcher.py`, `frontend\node_modules\.package-lock.json` e `frontend\dist\index.html` existem e estão atualizados em relação a `frontend/src`, `index.html`, `vite.config.js` e `package*.json`, inicia `pythonw.exe backend\launcher.py` diretamente (`CreateNoWindow = true`, sem qualquer flash de console).
  - Caso contrário (primeira execução ou frontend alterado após `git pull`), executa `iniciar.bat` normalmente para realizar setup/rebuild automático.
- **Segurança e repositório público:**
  - Adicionados `GitWatch.exe` e `*.lnk` ao `.gitignore`: apenas o código-fonte auditável (`backend/desktop/GitWatchLauncher.cs`) vai para o GitHub.
  - `iniciar.bat` foi atualizado para compilar `GitWatch.exe` automaticamente na máquina local quando ausente e quando o `csc.exe` estiver disponível.

## 3. Validação
- Compilação concluída sem avisos/erros: `GitWatch.exe` (`29184 bytes`, `GitWatch v0.2.0.0`).
- `git check-ignore -v GitWatch.exe` confirmando exclusão automática do controle de versão.
