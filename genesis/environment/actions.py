from dataclasses import dataclass
from enum import IntFlag
from struct import Struct

BODY = Struct(">32sBbbB")


class Button(IntFlag):
    W = 1
    A = 2
    S = 4
    D = 8
    JUMP = 16
    LEFT = 32
    RIGHT = 64


@dataclass(frozen=True, slots=True)
class Action:
    buttons: int = 0
    yaw: int = 0
    pitch: int = 0
    ticks: int = 4
    posture: int = 0
    command: int = 0
    operation: int = 0

    def values(self):
        return int(self.buttons), self.yaw, self.pitch, self.ticks, self.posture, self.command

    def encode(self, token, extended=False):
        if len(token) != 32 or not 0 <= self.buttons <= 127 or not 1 <= self.ticks <= 8:
            raise ValueError("인증 또는 입력 범위 오류")
        if max(abs(self.yaw), abs(self.pitch)) > 30:
            raise ValueError("시점 변화는 각 축 ±30도 이내")
        if not 0 <= self.posture <= 2 or not 0 <= self.command <= 11:
            raise ValueError("자세 또는 조작 범위 오류")
        if not extended and (self.posture or self.command):
            raise ValueError("확장 조작은 C 방식 연결 필요")
        base = BODY.pack(token, *self.values()[:4])
        return base + bytes((self.posture, self.command)) if extended else base


def sample(rng, config):
    turn = config["turn_degrees"]
    mask = rng.choice([0, Button.W, Button.S]) | rng.choice([0, Button.A, Button.D])
    mask |= rng.choice([0, Button.JUMP]) | rng.choice([0, Button.LEFT, Button.RIGHT])
    return Action(mask, rng.randint(-turn, turn), rng.randint(-turn, turn), config["action_ticks"])
