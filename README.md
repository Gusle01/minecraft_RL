# Project Genesis

Minecraft Java Edition 1.21.1 싱글플레이에서 직접 플레이하며 생존을 학습하는 로컬 연구 프로젝트다. 0.10.0 E 방식은 D의 성장 단계와 신체 감각에 게임 내 제작법과 아이템 정보를 추가한다. 좌표·시간·사망 플래그는 정책에 전달하지 않는다.

## E 방식

이전 서버와 게임을 종료하고 아래 설치와 실행 절차를 따른다. D 저장본에서 학습을 시작하면 기존 가중치와 옵티마이저, 성장 단계를 이어받는다. 새로 저장하는 genesis-e- 파일에만 보관 개수를 적용한다. 기존 C와 D 저장본은 평가할 때 해당 방식으로 동작한다.

관제실에서 영문 아이템이나 재료 이름으로 제작법을 검색할 수 있다. 재료가 충분한 목록과 지금 제작 가능한 목록을 구분한다. 게임에서 해금한 제작법이며 제작칸과 커서가 비어 있고 결과를 담을 공간이 있어야 한다. 3×3은 제작대를 열었을 때만 쓴다. 일반 제작법을 최대 1,024개 지원한다. 특수 조합과 화로 제련은 제작 명령 대상에서 제외한다.

Lv.3부터 손에 들기·설치·사용을, Lv.4부터 제작 선택을 허용한다. 음식의 허기 회복량, 도구 종류와 내구도, 설치 가능 여부와 경도, 연료 지속 시간, 조준한 블록의 경도와 채굴 속도 및 수확 가능 여부를 제공한다. 음식 사용은 최대 40틱 동안 유지한다. 실제 설치나 섭취 성공 여부는 게임이 결정한다. 어떤 재료를 찾아 무엇을 만들지는 정책이 선택한다.

## D에서 이어받은 성장 단계

| 단계 | 허용 범위 확장 | 다음 단계 경험 기준 | 최소~최대 스텝 |
|---|---|---|---|
| 0 이동 | 이동, 시점 | 8m 이동 | 64~256 |
| 1 탐험 | 점프, 달리기 | 지역 2곳 | 128~512 |
| 2 상호작용 | 좌우 클릭, 유지 시간 | 블록 파괴 | 256~1024 |
| 3 수집 | 핫바 선택 | 아이템 습득 | 256~1536 |
| 4 생존 | 웅크리기, 음식 사용 연습 | 섭취 | 256~2048 |
| 5 인벤토리 | 가방 전환, 가상 커서와 좌클릭 | GUI 클릭 4회 | 256~2048 |
| 6 제작 | GUI 우클릭으로 수량 분할, 조합 연습 | 제작 통계 발생 | 512~4096 |
| 7 자율 생존 | 버리기 포함 전체 | 계속 학습 | 제한 없음 |

최대 스텝에 도달해도 조작 범위를 확장한다. 단계 번호는 숙련도나 제작 성공을 증명하지 않는다. 이전 단계에서 기록한 발견도 인정한다. 슬롯과 가방은 다른 조작과 독립적으로 반복을 감지한다. 성장 기록과 단계 전환 사유는 관제실에서 확인한다. 보상 수치와 구간 한도는 configs/default.json의 growth에 있으며 재개 시 저장본의 설정을 사용한다.

## C 방식에서 유지한 기능

최초 32스텝은 직접 선택한 행동에서 다음 화면의 특징과 신체 변화를 예측하고 반대로 어떤 행동이 있었는지 추정하는 조작 연습에 쓴다. 이후 PPO와 RND 생존 학습 중에도 두 예측을 보조 과제로 유지한다. 이 연습 횟수는 조작 숙련을 보장하지 않는다. 공략, 플레이 시연, 행동별 보상은 사용하지 않는다.

기본 이동과 시점 외에 달리기, 웅크리기, 가방 열기·닫기, 한 개 버리기, 핫바 1~9와 조작 길이를 선택할 수 있다. 에이전트가 연 가방에서는 시점 조작과 클릭이 가상 커서에 적용된다. 인벤토리 밖의 게임 메뉴에서는 제어가 중단될 수 있다. 조작 검사에는 다른 월드와 분리된 runLab을 사용한다.

0.7.0 저장본은 처음 학습할 때 이전 모델과 옵티마이저를 가져온다. 새 모듈만 무작위 초기화한다. 새 저장본은 genesis-c- 접두사를 사용하며 C 방식 보관 개수에 이전 버전은 포함하지 않는다. 버전을 바꿀 때는 기존 서버와 게임을 종료한 뒤 setup.ps1과 start.ps1을 다시 실행한다. 브라우저도 새로고침한다.

## 관제실에서 시작하기

Windows에서는 학습 중에만 유휴 상태로 인한 자동 절전을 방지한다. 관제실 상단에서 요청 상태를 확인할 수 있다. 화면은 기존 설정대로 꺼진다. 일시정지와 종료 시 요청을 해제하며 재개하면 다시 적용한다. 평가와 무작위 실행에는 적용하지 않는다. 수동 절전, 전원 버튼이나 덮개 닫기 동작은 차단하지 않는다. 요청 실패가 표시되면 자동 절전 방지가 보장되지 않는다.

Windows x64, Python 3.10 또는 3.11, NVIDIA 드라이버와 Node.js 및 npm이 필요하다. 검증 환경은 Python 3.10.5와 Node.js 24.11.1이다. 저장소를 복제한 뒤 프로젝트 루트에서 실행한다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

설치가 끝난 PC는 두 번째 명령만 실행한다. 기존 0.2.0 실험 클라이언트가 열려 있으면 먼저 게임 메뉴에서 정상 종료한다. start.ps1은 실험 포트를 확인해 비어 있으면 새 월드를 열고 로컬 웹 서버를 시작한다. 기존 서버가 실행 중이면 다시 띄우지 않는다. 게임 HUD가 표시된 후 [관제실](http://127.0.0.1:8765)을 연다. 서버만 실행하려면 `.\.venv\Scripts\python.exe serve.py`를 사용한다.

1. 처음에는 스텝 한도에 64를 입력하고 학습 시작을 누른다. 0은 수동 종료까지 진행한다. 한도는 이번 실행 구간에만 적용된다. 실험 월드에서 이동과 블록 조작이 발생한다.
2. 일반 종료는 남은 경험까지 갱신하고 저장한다. 긴급 정지는 새 행동 요청을 중단하고 미저장 구간을 버린다. 이미 전송한 키는 최대 8클라이언트 틱 동안 적용될 수 있다. 게임 일시정지는 Esc로 직접 한다.
3. 일시정지는 진행 중인 경험을 갱신하고 통신을 닫는다. 월드 시간은 계속 흐르므로 일시정지 중 사망은 집계되지 않을 수 있다. 재개 시 화면을 다시 관측하고 단기 기억을 초기화한다. 관제실 탭만 닫아도 서버는 계속 실행된다.
4. 서버 시작 시 최신 체크포인트를 선택한다. 실행을 종료한 상태에서 다른 파일을 불러오거나 설정을 변경할 수 있다. 설정은 다음 학습 저장 시 함께 기록된다. 과거 저장본에서 학습하면 새 파일이 생성되며 기본 보관 개수 8개를 초과하면 오래된 파일부터 정리한다.
5. 비교하려면 같은 스텝 한도로 무작위, 모델 평가, 기억 초기화 평가를 각각 실행한다. 마지막 모드는 매 행동 직전 LSTM 상태를 지운다. 가중치와 RND 통계는 평가 중 바뀌지 않는다. 월드는 계속 진행되므로 이 수치만으로 모델의 우열을 판단할 수 없다.

게임이 종료되거나 메뉴가 열려 행동이 거부되면 관제실에 오류가 표시된다. 게임을 복귀시킨 후 저장된 모델을 선택해 시작한다. 학습 중 play.py를 동시에 실행하지 않는다. 활동 로그는 logs/tensorboard, 평가 기록은 logs/evaluations, 모델은 checkpoints에 보관한다. 로컬 파일은 Git에서 제외한다. TensorBoard는 별도 터미널에서 다음과 같이 실행한다.

```powershell
.\.venv\Scripts\tensorboard.exe --logdir logs/tensorboard --host 127.0.0.1
```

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

진단에서 GPU 역전파 성공, 회귀 검사에서 OK, 빌드에서 BUILD SUCCESSFUL을 확인한다. 결과물은 minecraft-mod/build/libs/genesis-0.10.0.jar다.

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

기본 주소는 127.0.0.1이며 일반 게임은 47321, 실험 월드는 47322, 대시보드는 8765를 사용한다. configs/default.json에서 학습과 보상 설정을 변경한다. 화면 크기는 전송 규격에 맞춰 96×96으로 고정된다.

[요구사항 원문](docs/PROJECT.md) · [구조 및 프로토콜](docs/ARCHITECTURE.md) · [기술 검토](docs/DECISIONS.md) · [계획](docs/ROADMAP.md) · [현재 상태](docs/PROGRESS.md) · [실험 기록](docs/EXPERIMENTS.md)
