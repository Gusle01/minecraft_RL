import gymnasium as gym
import numpy as np
from gymnasium import spaces
from .actions import Action
from .guide import Guide
from .journey import Journey
from .minecraft import Minecraft
from .knowledge import Knowledge, OPTIONS, WIDTH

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


def observe(frame, previous, body, knowledge=None):
    if knowledge is None:
        knowledge = Knowledge().build({})
    return {"rgb": np.frombuffer(frame.rgb, np.uint8).reshape(96, 96, 3).copy(),
            "previous": np.array(previous[:9], dtype=np.int64), "knowledge": knowledge,
            "body": np.asarray(body.vector(), dtype=np.float32)}


class SurvivalEnv(gym.Env):
    def __init__(self, config, root, transport=None):
        self.config = config
        self.game = transport or Minecraft(config, root)
        self.book = Knowledge()
        self.guided = False
        self.advanced = False
        self.journey = Journey()
        self.action_space = spaces.MultiDiscrete((*DIMS, OPTIONS))
        self.observation_space = spaces.Dict({
            "body": spaces.Box(0., 1., (6,), np.float32),
            "knowledge": spaces.Box(-1., 1., (OPTIONS, WIDTH), np.float32),
            "rgb": spaces.Box(0, 255, (96, 96, 3), np.uint8),
            "previous": spaces.MultiDiscrete(DIMS)})
        self.connected = False
        self.state = None

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.guide = Guide()
        if self.state is not None and self.state.reward.dead:
            self.journey.new_life()
        if not self.connected:
            self.game.__enter__()
            self.connected = True
        for _ in range(2):
            frame, state, self.wide, body = self.game.step(Action(ticks=1), preview=True)
            if not state.reward.dead:
                self.state = state
                return observe(frame, [0]*len(DIMS), body, self.features(body)), {}
        raise RuntimeError("부활을 확인하지 못했습니다")

    def features(self, body, action=None):
        previous = 0 if action is None else int(action[9])
        rows = self.book.build(getattr(self.game, "knowledge", {}), self.state.gui, previous)
        if self.guided:
            self.guide.plan(rows, getattr(self.game,"knowledge",{}), body, self.state.night,
                            self.state.gui, action)
        data = getattr(self.game,"knowledge",{})
        if self.advanced and "motion" in data.get("scene",{}):
            self.journey.update(data,body,self.state.night,self.state.events,self.state.reward.dead,action)
            if not self.state.reward.dead:
                self.journey.advise(self.guide.summary,rows,data,body,self.state.night,self.state.gui)
        self.surplus = rows[:,51]<0
        self.valid = rows[:,0].astype(bool)
        return rows

    def step(self, action):
        if self.state is None or self.state.reward.dead:
            raise RuntimeError("에피소드 초기화 필요")
        if not self.action_space.contains(action):
            raise ValueError("행동 범위 오류")
        op = int(action[9])
        if op and not self.valid[op]:
            op = 0
            action = np.zeros_like(action)
        self.journey.surplus = bool(self.surplus[op])
        request = (Action(ticks=8 if op >= 39 else 2, operation=op)
                   if op else decode(action[:9], self.config))
        frame, state, self.wide, body = self.game.step(request, preview=True)
        reward = survival(self.state, state, self.config["reward"])
        self.state = state
        return observe(frame, action, body, self.features(body, action)), reward, state.reward.dead, False, {}

    def close(self):
        if self.connected:
            self.game.__exit__(None, None, None)
            self.connected = False
        self.state = None
