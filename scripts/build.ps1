param([ValidateSet('build','runClient','offlineTest')]$Task='build')
$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
    $env:PYTHONIOENCODING='utf-8'
    $env:JAVA_HOME=(Get-ChildItem .tools\jdk-21* -Directory | Select-Object -First 1).FullName
    $env:GRADLE_USER_HOME="$PWD\.tools\cache"
    if ($Task -eq 'offlineTest') {
        & "$env:JAVA_HOME\bin\javac.exe" -encoding UTF-8 -d .tools minecraft-mod/src/main/java/genesis/Bridge.java tests/Fixture.java
        if ($LASTEXITCODE) {throw 'javac'}
        & .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    } else {
        & .\.tools\gradle-8.12\bin\gradle.bat -p minecraft-mod $Task --max-workers=4
    }
    if ($LASTEXITCODE) {throw $Task}
} finally { Pop-Location }
