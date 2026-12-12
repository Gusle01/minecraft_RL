import gymnasium as gym
import numpy as np
from gymnasium import spaces
from .actions import Action
from .minecraft import Minecraft

# 앞뒤, 좌우, 점프, 클릭, 수평, 수직
BASE_DIMS = (3, 3, 2, 3, 3, 3)
DIMS = (*BASE_DIMS, 3, 12, 3)
LABELS = (("정지", "W", "S"), ("중립", "A", "D"), ("지상", "점프"),
          ("없음", "좌클릭", "우클릭"), ("고정", "왼쪽", "오른쪽"), ("유지", "위", "아래"),
          ("걷기", "달리기", "웅크리기"),
          ("유지", "가방 열기·닫기", "버리기", *(f"슬롯 {i}" for i in range(1, 10))),
          ("기본", "짧게", "길게"))


def decode(indices, config):
    f, s, j, c, x, y, posture, command, duration = map(int, indices)
    buttons = (0, 1, 4)[f] | (0, 2, 8)[s] | (j << 4) | (0, 32, 64)[c]
    angle = config["turn_degrees"]
    ticks = (config["action_ticks"], 2, 8)[duration]
    return Action(buttons, (0, -angle, angle)[x], (0, -angle, angle)[y], ticks, posture, command)


def survival(before, after, weights):
    elapsed = (after.tick - before.tick) / 20
    if elapsed < 0:
        raise RuntimeError("월드 시간 역행 감지")
    damage = max(0, before.reward.health - after.reward.health)
    return float(elapsed * weights["second"] + damage * weights["damage"]
                 + int(after.reward.dead) * weights["death"])


def observe(frame, previous, body):
    return {"rgb": np.frombuffer(frame.rgb, np.uint8).reshape(96, 96, 3).copy(),
            "previous": np.array(previous, dtype=np.int64),
            "body": np.asarray(body.vector(), dtype=np.float32)}


class SurvivalEnv(gym.Env):
    def __init__(self, config, root, transport=None):
        self.config = config
        self.game = transport or Minecraft(config, root)
        self.action_space = spaces.MultiDiscrete(DIMS)
        self.observation_space = spaces.Dict({
            "body": spaces.Box(0., 1., (6,), np.float32),
            "rgb": spaces.Box(0, 255, (96, 96, 3), np.uint8),
            "previous": spaces.MultiDiscrete(DIMS)})
        self.connected = False
        self.state = None

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if not self.connected:
            self.game.__enter__()
            self.connected = True
        for _ in range(2):
            frame, state, self.wide, body = self.game.step(Action(ticks=1), preview=True)
            if not state.reward.dead:
                self.state = state
                return observe(frame, [0]*len(DIMS), body), {}
        raise RuntimeError("부활을 확인하지 못했습니다")

    def step(self, action):
        if self.state is None or self.state.reward.dead:
            raise RuntimeError("에피소드 초기화 필요")
        if not self.action_space.contains(action):
            raise ValueError("행동 범위 오류")
        frame, state, self.wide, body = self.game.step(decode(action, self.config), preview=True)
        reward = survival(self.state, state, self.config["reward"])
        self.state = state
        return observe(frame, action, body), reward, state.reward.dead, False, {}

    def close(self):
        if self.connected:
            self.game.__exit__(None, None, None)
            self.connected = False
        self.state = None
