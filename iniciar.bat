@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [GitWatch] Criando ambiente virtual Python...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERRO] Nao foi possivel criar o ambiente virtual. Verifique se o Python 3.11+ esta instalado.
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

if not exist "frontend\dist\index.html" (
    echo [GitWatch] Compilando interface grafica React/Vite...
    pushd frontend
    call npm install
    call npm run build
    popd
)

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "backend\launcher.py"
) else (
    start "" ".venv\Scripts\python.exe" "backend\launcher.py"
)
exit /b 0
