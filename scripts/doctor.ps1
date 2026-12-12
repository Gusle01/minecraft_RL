$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
    Get-Command py,python,java,javac,git,nvidia-smi -ErrorAction SilentlyContinue | Format-Table Name,Source
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
    & (Get-ChildItem .tools\jdk-21*\bin\java.exe | Select-Object -First 1).FullName -version
    & .\.venv\Scripts\python.exe -V
    & .\.venv\Scripts\python.exe main.py gpu
    if ($LASTEXITCODE) {throw 'CUDA'}
} finally { Pop-Location }
