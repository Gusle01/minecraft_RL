param([string]$Python)
$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
    New-Item -ItemType Directory -Force .tools,logs,recordings,checkpoints | Out-Null
    if (!(Test-Path .venv\Scripts\python.exe)) {
        if ($Python) { & $Python -m venv .venv }
        elseif (Test-Path "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe") {
            & "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe" -m venv .venv
        } else { py -3.11 -m venv .venv }
        if ($LASTEXITCODE) { throw 'venv' }
    }
    & .\.venv\Scripts\python.exe -m pip install numpy==1.26.4
    if ($LASTEXITCODE) {throw 'numpy'}
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE) {throw 'torch'}
    & .\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
    if ($LASTEXITCODE) {throw 'training'}
    npm.cmd --prefix dashboard ci --no-audit --no-fund
    if ($LASTEXITCODE) {throw 'npm ci'}
    npm.cmd --prefix dashboard run build
    if ($LASTEXITCODE) {throw 'dashboard'}
    function Install-GenesisArchive($Name,$Url,$Digest) {
        $file=".tools\$Name.zip"
        if (!(Test-Path $file) -or (Get-FileHash $file).Hash -ne $Digest) {
            curl.exe -fsSL --retry 2 $Url -o $file
            if ($LASTEXITCODE -or (Get-FileHash $file).Hash -ne $Digest) {throw $Name}
        }
        tar.exe -xf $file -C .tools
        if ($LASTEXITCODE) { throw $Name }
    }
    if (!(Test-Path .tools\jdk-21*\bin\javac.exe)) {
        $pkg=(Invoke-RestMethod 'https://api.adoptium.net/v3/assets/latest/21/hotspot?architecture=x64&image_type=jdk&os=windows')[0].binary.package
        Install-GenesisArchive jdk $pkg.link $pkg.checksum
    }
    if (!(Test-Path .tools\gradle-8.12\bin\gradle.bat)) {
        Install-GenesisArchive gradle 'https://services.gradle.org/distributions/gradle-8.12-bin.zip' '7a00d51fb93147819aab76024feece20b6b84e420694101f276be952e08bef03'
    }
    & .\.venv\Scripts\python.exe -m pip check
    if ($LASTEXITCODE) {throw 'pip check'}
} finally { Pop-Location }
