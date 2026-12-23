@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" goto :SETUP_VENV
goto :CHECK_FRONTEND

:SETUP_VENV
echo [GitWatch] Criando ambiente virtual Python...
python -m venv .venv
if errorlevel 1 (
    echo [ERRO] Nao foi possivel criar o ambiente virtual. Verifique se o Python 3.11+ esta instalado.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt

:CHECK_FRONTEND
set "NEED_BUILD=0"
set "NEED_INSTALL=0"

if not exist "frontend\dist\index.html" set "NEED_BUILD=1"
if not exist "frontend\node_modules" set "NEED_INSTALL=1"

if "%NEED_INSTALL%"=="1" goto :RUN_NPM_INSTALL
if "%NEED_BUILD%"=="1" goto :CHECK_DEPS_AND_BUILD

rem Verifica se o codigo-fonte do frontend ou dependencias ficaram mais novos que o build apos git pull
powershell -NoProfile -Command "$dist='frontend\dist\index.html'; if(-not (Test-Path $dist)){exit 1}; $dTime=(Get-Item $dist).LastWriteTimeUtc; $lock='frontend\node_modules\.package-lock.json'; $pkgFiles=@('frontend\package.json','frontend\package-lock.json') | Where-Object {Test-Path $_}; $depsNewer=$false; if(Test-Path $lock){$lTime=(Get-Item $lock).LastWriteTimeUtc; foreach($p in $pkgFiles){if((Get-Item $p).LastWriteTimeUtc -gt $lTime){$depsNewer=$true}}}; if($depsNewer){exit 2}; $srcFiles=@('frontend\index.html','frontend\vite.config.js') | Where-Object {Test-Path $_}; foreach($f in $srcFiles){if((Get-Item $f).LastWriteTimeUtc -gt $dTime){exit 1}}; if(Test-Path 'frontend\src'){$latest=Get-ChildItem 'frontend\src' -Recurse -File | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1; if($latest -and $latest.LastWriteTimeUtc -gt $dTime){exit 1}}; exit 0"
if errorlevel 2 goto :RUN_NPM_INSTALL
if errorlevel 1 goto :RUN_NPM_BUILD
goto :START_APP

:CHECK_DEPS_AND_BUILD
powershell -NoProfile -Command "$lock='frontend\node_modules\.package-lock.json'; $pkgFiles=@('frontend\package.json','frontend\package-lock.json') | Where-Object {Test-Path $_}; if(-not (Test-Path $lock)){exit 2}; $lTime=(Get-Item $lock).LastWriteTimeUtc; foreach($p in $pkgFiles){if((Get-Item $p).LastWriteTimeUtc -gt $lTime){exit 2}}; exit 0"
if errorlevel 2 goto :RUN_NPM_INSTALL
goto :RUN_NPM_BUILD

:RUN_NPM_INSTALL
echo [GitWatch] Instalando dependencias e compilando interface React/Vite...
pushd frontend
call npm install
if errorlevel 1 (
    popd
    echo [ERRO] Falha ao executar npm install. Verifique se o Node.js esta instalado.
    pause
    exit /b 1
)
call npm run build
if errorlevel 1 (
    popd
    echo [ERRO] Falha ao compilar a interface frontend.
    pause
    exit /b 1
)
popd
goto :START_APP

:RUN_NPM_BUILD
echo [GitWatch] Interface desatualizada detectada. Recompilando React/Vite...
pushd frontend
call npm run build
if errorlevel 1 (
    popd
    echo [ERRO] Falha ao compilar a interface frontend.
    pause
    exit /b 1
)
popd
goto :START_APP

:START_APP
set "BUILT_EXE=0"
rem Gera o inicializador visual GitWatch.exe localmente (sem binarios no Git) se ainda nao existir
if not exist "GitWatch.exe" if exist "backend\desktop\GitWatchLauncher.cs" if exist "assets\gitwatch.ico" (
    if exist "%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" (
        echo [GitWatch] Compilando inicializador visual GitWatch.exe...
        "%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /optimize+ /win32icon:assets\gitwatch.ico /out:GitWatch.exe backend\desktop\GitWatchLauncher.cs >nul 2>&1
        if not errorlevel 1 if exist "GitWatch.exe" set "BUILT_EXE=1"
    )
)
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "backend\launcher.py"
) else (
    start "" ".venv\Scripts\python.exe" "backend\launcher.py"
)
if "%BUILT_EXE%"=="1" (
    echo.
    echo ====================================================================
    echo  [GitWatch] GitWatch.exe compilado com sucesso!
    echo  O executavel esta pronto na pasta do projeto.
    echo  Nas proximas vezes, basta abrir diretamente o GitWatch.exe.
    echo ====================================================================
    echo.
    timeout /t 6 >nul
)
exit /b 0
