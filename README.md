# Project Genesis

Minecraft Java Edition 싱글플레이에서 화면과 이전 행동 이력으로 생존을 학습하는 로컬 연구 프로젝트다. 현재 구현은 **GPU 검사와 읽기 전용 게임 통신**까지다. 조작, 화면 캡처, 보상 계산 및 학습은 아직 실행하지 않는다.

## Windows PowerShell

저장소를 복제한 상위 폴더에서 시작한다. 새 PC에서는 64비트 Python 3.10 또는 3.11과 NVIDIA 드라이버를 준비한다. setup은 로컬 Python310 경로 또는 py -3.11을 사용한다. 경로를 지정하려면 setup.ps1 뒤에 -Python 'C:\경로\python.exe'를 붙인다. 최초 설치 및 게임 빌드는 인터넷과 수 GB의 디스크가 필요하다.

```powershell
Set-Location .\minecraft_RL
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\doctor.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 offlineTest
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 build
```

진단에서 GPU 역전파 성공, 회귀 검사에서 OK, 빌드에서 BUILD SUCCESSFUL을 확인한다. 결과물은 minecraft-mod/build/libs/genesis-0.1.0.jar다.

## 실제 게임 검사

개발용 게임이 이미 열렸으면 중복 실행하지 않는다. 닫혀 있다면 첫 터미널에서 아래 명령을 실행한다. 개발용 데이터는 minecraft-mod/run 안에 저장된다. 최초 리소스 다운로드에서 일시적인 .lock 접근 오류가 발생하면 종료 후 같은 명령으로 재시도한다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 runClient
```

두 번째 터미널에서 메뉴 통신을 확인한다.

```powershell
Set-Location .\minecraft_RL
.\.venv\Scripts\python.exe main.py probe --allow-menu --count 3
```

싱글플레이 테스트 월드를 열고 다음 명령을 실행한다. 창 전환으로 게임이 일시정지되면 틱이 정지할 수 있으므로 실행 직후 게임으로 돌아간다.

```powershell
.\.venv\Scripts\python.exe main.py probe --count 100
```

로그 logs/probe.log에서 스텝, tick, health, hunger, dead, position을 확인한다. 월드에서 나와 대기 응답으로 전환되는지 확인한다. 기본 검사는 월드 응답이 한 번도 없으면 실패한다. 종료 시 게임 메뉴에서 정상 종료한다. 로그에는 좌표가 포함되어 Git에서 제외한다.

기본 주소는 127.0.0.1이고 포트는 47321이다. 포트를 바꾸려면 configs/default.json과 게임 JVM의 -Dgenesis.port 값을 일치시킨다. vision과 reward는 후속 단계의 설정 초안이다.

[요구사항 원문](docs/PROJECT.md) · [구조 및 프로토콜](docs/ARCHITECTURE.md) · [기술 검토](docs/DECISIONS.md) · [계획](docs/ROADMAP.md) · [현재 상태](docs/PROGRESS.md) · [실험 기록](docs/EXPERIMENTS.md)
