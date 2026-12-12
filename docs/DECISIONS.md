# 초기 결정과 타당성

- 기존 Java 8, JDK 14와 분리해 Temurin 21, Gradle 8.12, Loom 1.9.2, Loader 0.16.10, Yarn 1.21.1+build.3을 사용한다. [Fabric 1.21 계열 안내](https://fabricmc.net/2024/05/31/121.html)를 참고했다. 현재는 클라이언트 초기화만 필요해 Fabric API 의존성을 생략했다.
- 기본 Python 별칭과 py 탐색이 실패해 설치된 64비트 Python 3.10.5를 직접 사용했다. [PyTorch 공식 배포 조합](https://pytorch.org/get-started/previous-versions/) 중 2.6.0 cu124를 검증했다. 재구축 시 3.11도 후보지만 별도 검증한다. 표준 라이브러리 JSON으로 통신 설정을 읽는다.
- 후속 후보는 [Stable-Baselines3 2.6](https://pypi.org/project/stable-baselines3/2.6.0/), [sb3-contrib 2.6](https://pypi.org/project/sb3-contrib/2.6.0/), Gymnasium 1.1.1이다. 설치 및 학습은 아직 검증하지 않았다. 이전 행동을 함께 쓰려면 별도 특징 추출기로 RGB와 행동을 인코딩한 뒤 LSTM에 전달한다.
- 게임 854×480 한 개와 96×96 RGB 5Hz로 시작한다. 128스텝 원본 화면은 약 3.38MiB다. CNN 출력은 256차원으로 축소하고 LSTM 128, 미니배치 16부터 실측한다. 활성화, 옵티마이저, 게임 렌더링이 VRAM을 공유하므로 8GB 적합성은 동시 실행에서 판단한다.
- 실시간 5Hz라면 100만 전이에 최소 55.6시간이 걸린다. 학습 갱신 중 게임이 진행되면 행동과 결과의 대응이 깨진다. 틱 제어와 프레임 지연 측정이 PPO보다 먼저다.
- 생존 보상은 게임 경과 시간으로 계산하고 사망은 한 번만 반영한다. 정지 전략과 화면 회전, 동적 HUD에 대한 RND 편향을 행동 반복률과 미사용 시드의 생존·탐험 통계로 감시한다. 제작 등 긴 행동열을 우연히 발견할 가능성은 낮고 도달 수준은 보장할 수 없다.
