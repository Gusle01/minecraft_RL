# Project Genesis

Minecraft Java Edition 싱글플레이에서 화면과 이전 행동 이력으로 생존을 학습하는 로컬 연구 프로젝트다. 0.2.0은 RGB 관측, 게임 입력, 자동 부활과 무작위 행동 검사를 지원한다. 신경망 학습은 아직 시작하지 않는다.

## 실험 월드에서 조작하기

설치 후 프로젝트 루트의 PowerShell에서 다음 명령을 실행한다. 이미 실험 월드가 실행 중이면 두 번째 터미널만 사용한다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 runLab
```

매 실행마다 minecraft-mod/run/lab/saves 아래에 별도 서바이벌 월드를 생성한다. 자동 일시정지를 끄므로 창을 전환해도 시간이 흐른다. 화면에 HUD가 보인 뒤 같은 프로젝트 루트의 두 번째 터미널에서 실행한다.

```powershell
.\.venv\Scripts\python.exe play.py --count 5
.\.venv\Scripts\python.exe play.py --random --count 100 --seed 42
```

첫 명령은 이동과 클릭 없이 관측한다. 두 번째는 이동, 점프, 시점과 블록 파괴 및 사용을 무작위로 조합하므로 월드가 바뀔 수 있다. 실제 입력 화면은 logs/latest.png에서 확인한다. Ctrl+C로 중지한다. 입력은 최대 8클라이언트 틱까지만 유지된다. 게임 메뉴를 열면 다음 행동이 거부된다. 사망을 관측하면 일반 월드에서 부활을 요청하고 이 실행은 끝난다. 메뉴나 로딩 중에는 월드로 돌아온 뒤 다시 실행한다.

일반 runClient에서 조작하려면 play.py에 --client를 추가한다. 일반 월드의 자동 일시정지 설정은 변경하지 않는다. 동일한 포트에 다른 진단 프로그램을 함께 연결하지 않는다.

### 자동 부활 통합 검사

첫 터미널에서 아래 명령을 실행하고 두 번째에서 Python 검사를 실행한다. 전용 포트 47323의 새 테스트 월드에서만 세 번째 프레임 뒤 사망을 발생시킨다. 열 번째 응답 뒤 클라이언트가 종료된다. 저장된 테스트 월드는 자동 삭제하지 않는다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 runRespawnTest
.\.venv\Scripts\python.exe -m tests.live_respawn
```

## Windows PowerShell

저장소를 복제한 상위 폴더에서 시작한다. 새 PC에서는 64비트 Python 3.10 또는 3.11과 NVIDIA 드라이버를 준비한다. setup은 로컬 Python310 경로 또는 py -3.11을 사용한다. 경로를 지정하려면 setup.ps1 뒤에 -Python 'C:\경로\python.exe'를 붙인다. 최초 설치 및 게임 빌드는 인터넷과 수 GB의 디스크가 필요하다.

```powershell
Set-Location .\minecraft_RL
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\doctor.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 offlineTest
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 build
```

진단에서 GPU 역전파 성공, 회귀 검사에서 OK, 빌드에서 BUILD SUCCESSFUL을 확인한다. 결과물은 minecraft-mod/build/libs/genesis-0.2.0.jar다.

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
