"""runRespawnTest 전용으로 새로 생성된 일회성 월드에서만 실행한다."""
import socket
import time
from pathlib import Path

from genesis.environment.actions import Action
from genesis.environment.minecraft import exchange

token_path = Path("minecraft-mod/run/respawn-test/genesis.token")
deadline = time.monotonic() + 120
frames = []
while time.monotonic() < deadline and not frames:
    try:
        token = token_path.read_bytes()
        with socket.create_connection(("127.0.0.1", 47323), 4) as sock:
            for step in range(100):
                try:
                    frame, stats = exchange(sock, step, token, Action())
                except RuntimeError:
                    time.sleep(0.25)
                    continue
                frames.append(stats.reward.dead)
                print(stats.tick, stats.reward, len(frame.rgb), flush=True)
                if len(frames) == 10:
                    break
    except (FileNotFoundError, ConnectionError, TimeoutError):
        if frames:
            raise
        time.sleep(1)
if len(frames) != 10 or frames[0] or frames.count(True) != 1 or frames[-1]:
    raise AssertionError(frames)
print("사망 신호와 부활 후 생존 확인")
