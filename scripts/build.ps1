param([ValidateSet('build','runClient','runLab','runRespawnTest','offlineTest')]$Task='build')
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
        if ($Task -in 'runLab','runRespawnTest') {
            $dir=if ($Task -eq 'runLab') {'lab'} else {'respawn-test'}
            $folder="minecraft-mod/run/$dir"
            New-Item -ItemType Directory -Force $folder | Out-Null
            if (!(Test-Path "$folder/options.txt")) {
                Set-Content "$folder/options.txt" -Encoding ascii -Value @('version:3955','onboardAccessibility:false','renderDistance:5','simulationDistance:5','maxFps:45','pauseOnLostFocus:false','soundCategory_master:0.0')
            }
        }
        & .\.tools\gradle-8.12\bin\gradle.bat -p minecraft-mod $Task --max-workers=4
    }
    if ($LASTEXITCODE) {throw $Task}
} finally { Pop-Location }
