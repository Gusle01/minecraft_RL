$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
    if (!(Test-Path .venv\Scripts\python.exe)) { throw 'scripts/setup.ps1' }
    if (!(Test-Path dashboard/dist/app.js)) {
        npm.cmd --prefix dashboard run build
        if ($LASTEXITCODE) { throw 'dashboard' }
    }
    if (!(Get-NetTCPConnection -LocalPort 47322 -State Listen -ErrorAction SilentlyContinue)) {
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PWD.Path + '\scripts\build.ps1" runLab'
        New-Item -ItemType Directory -Force logs | Out-Null
        $lab=Start-Process powershell.exe -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput "$PWD\logs\lab.out.log" -RedirectStandardError "$PWD\logs\lab.err.log"
        Write-Host "Minecraft PID $($lab.Id)"
    }
    Write-Host 'http://127.0.0.1:8765'
    if (!(Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue)) {
        & .\.venv\Scripts\python.exe serve.py
        if ($LASTEXITCODE) {throw 'serve.py'}
    }
} finally { Pop-Location }
