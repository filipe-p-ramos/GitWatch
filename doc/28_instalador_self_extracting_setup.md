# Memorial Técnico — Marco 28: Instalador Gráfico `GitWatch-Setup-v0.2.0.exe`

## 1. Objetivo e Motivação
Na Release `v0.2.0`, o anexo anterior (`GitWatch.exe`, 29 KB) era apenas o **launcher** que exigia estar dentro da pasta raiz do projeto — quando alguém baixava diretamente pela Release em `Downloads`, recebia erro de `iniciar.bat não encontrado`. A solução correta para usuários finais é um **instalador real** autônomo (`GitWatch-Setup-v0.2.0.exe`).

## 2. Arquitetura e Segurança
- **`installer/GitWatchSetup.cs`** (Windows Forms, tema escuro nativo alinhado ao GitWatch, zero dependências externas — compilado via `csc.exe` nativo do Windows):
  - Permite escolher a pasta de instalação (padrão `%LOCALAPPDATA%\Programs\GitWatch`, sem exigir privilégios de administrador).
  - Extrai o pacote `GitWatch.payload.zip` embutido como recurso gerenciado com **defesa anti-*Zip Slip* (*Path Traversal*)** (`destPath.StartsWith(rootFull, StringComparison.OrdinalIgnoreCase)`).
  - Em atualizações sobre uma pasta já existente, **preserva intactos** `.env` e `data/config.json`.
  - Detecta `git` e `python` (oferecendo abrir os sites oficiais caso faltem).
  - Cria o ambiente virtual `.venv` e instala `requirements.txt` em thread separada com barra de progresso e log em tempo real.
  - Cria atalhos `.lnk` na **Área de Trabalho** e no **Menu Iniciar** apontando para `GitWatch.exe` com `assets/gitwatch.ico`, e opcionalmente inicia o app ao concluir.
- **`installer/build_installer.ps1`**:
  - Monta staging **estritamente limpo** (`GitWatch.exe`, `iniciar.bat`, `requirements.txt`, `.env.example`, `README.md`, `assets/`, `backend/` sem `__pycache__`, `frontend/` incluindo **`frontend/dist/`** já compilado para que o usuário final **não precise de Node.js**).
  - **Trava de segurança:** aborta o build se `.env`, `.git`, `.venv`, `node_modules`, `data`, `logs`, `*.log`, `*.key`, `*.pem` ou `*.pfx` aparecerem no staging.
  - Gera **`installer/dist/GitWatch-Setup-v0.2.0.exe`** (`279.5 KB`) e remove os arquivos temporários.
- **`.gitignore`**: adicionados `installer/dist/`, `installer/_staging/` e `installer/*.zip` para manter binários fora da árvore do Git.

## 3. Publicação e Validação
- Inspecionado o recurso `GitWatch.payload.zip` diretamente dentro do `.exe` compilado: **50 entradas válidas**, **`0` entradas proibidas**.
- Atualizada a **GitHub Release `v0.2.0`**: removido o antigo anexo `GitWatch.exe` (launcher solto) e publicado **`GitWatch-Setup-v0.2.0.exe`**.
