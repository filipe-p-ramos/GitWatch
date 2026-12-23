param(
    [string]$Version = "0.2.5"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$fw = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319"
$csc = Join-Path $fw "csc.exe"
if (-not (Test-Path $csc)) {
    throw "Compilador csc.exe nao encontrado em $csc"
}

if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "[Setup Build] Compilando frontend React/Vite..."
    Push-Location frontend
    npm run build
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Falha ao compilar frontend" }
    Pop-Location
}

if (-not (Test-Path "GitWatch.exe")) {
    Write-Host "[Setup Build] Compilando launcher GitWatch.exe..."
    & $csc /nologo /target:winexe /optimize+ /win32icon:assets\gitwatch.ico /out:GitWatch.exe backend\desktop\GitWatchLauncher.cs
    if ($LASTEXITCODE -ne 0) { throw "Falha ao compilar GitWatch.exe" }
}

$distDir = Join-Path $PSScriptRoot "dist"
$staging = Join-Path $PSScriptRoot "_staging"
$payloadZip = Join-Path $PSScriptRoot "payload.zip"
$outExe = Join-Path $distDir "GitWatch-Setup-v$Version.exe"

New-Item -ItemType Directory -Force -Path $distDir | Out-Null
if (Test-Path $staging) { Remove-Item -Recurse -Force $staging }
if (Test-Path $payloadZip) { Remove-Item -Force $payloadZip }
New-Item -ItemType Directory -Force -Path $staging | Out-Null

# Copia apenas arquivos públicos/necessários (NUNCA .env, data/, logs/, .venv/, node_modules/)
$rootFiles = @("GitWatch.exe", "iniciar.bat", "requirements.txt", ".env.example", "README.md")
foreach ($f in $rootFiles) {
    if (Test-Path $f) {
        Copy-Item $f -Destination (Join-Path $staging $f) -Force
    }
}

# Assets necessários
New-Item -ItemType Directory -Force -Path (Join-Path $staging "assets") | Out-Null
foreach ($a in @("assets\gitwatch.ico", "assets\gitwatch_toast.png")) {
    if (Test-Path $a) {
        Copy-Item $a -Destination (Join-Path $staging $a) -Force
    }
}

# Backend (sem __pycache__ nem .pyc)
Copy-Item "backend" -Destination (Join-Path $staging "backend") -Recurse -Force
Get-ChildItem (Join-Path $staging "backend") -Recurse -Force | Where-Object {
    $_.Name -eq "__pycache__" -or $_.Extension -in @(".pyc", ".pyo")
} | Sort-Object FullName -Descending | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

# Frontend (src + config + dist já compilado — usuário final não precisa de Node.js!)
New-Item -ItemType Directory -Force -Path (Join-Path $staging "frontend") | Out-Null
foreach ($ff in @("frontend\index.html", "frontend\package.json", "frontend\package-lock.json", "frontend\vite.config.js")) {
    if (Test-Path $ff) {
        Copy-Item $ff -Destination (Join-Path $staging $ff) -Force
    }
}
Copy-Item "frontend\src" -Destination (Join-Path $staging "frontend\src") -Recurse -Force
Copy-Item "frontend\dist" -Destination (Join-Path $staging "frontend\dist") -Recurse -Force

# Trava de segurança: aborta se qualquer item sensível entrar no pacote
$forbidden = Get-ChildItem $staging -Recurse -Force | Where-Object {
    $_.Name -in @(".env", ".git", ".venv", "node_modules", "data", "logs") -or
    $_.Extension -in @(".log", ".key", ".pem", ".pfx")
}
if ($forbidden) {
    Remove-Item -Recurse -Force $staging
    throw "ABORTADO: arquivo/pasta proibido detectado no pacote de instalacao: $($forbidden.FullName -join ', ')"
}

Write-Host "[Setup Build] Gerando payload.zip limpo..."
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($staging, $payloadZip, [System.IO.Compression.CompressionLevel]::Optimal, $false)

Write-Host "[Setup Build] Compilando $outExe ..."
& $csc /nologo /target:winexe /optimize+ `
    /win32icon:assets\gitwatch.ico `
    /r:System.IO.Compression.dll `
    /r:System.IO.Compression.FileSystem.dll `
    /resource:"$payloadZip,GitWatch.payload.zip" `
    /out:"$outExe" `
    (Join-Path $PSScriptRoot "GitWatchSetup.cs")

if ($LASTEXITCODE -ne 0) {
    throw "Falha ao compilar GitWatch-Setup-v$Version.exe"
}

Remove-Item -Recurse -Force $staging
Remove-Item -Force $payloadZip

$info = Get-Item $outExe
Write-Host "[Setup Build] OK! Gerado: $($info.FullName) ($([math]::Round($info.Length / 1KB, 1)) KB)"
