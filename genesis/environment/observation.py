from dataclasses import dataclass
from struct import Struct
from math import isfinite

BODY = Struct(">6f")
SENSES = ("health", "food", "air", "hurt", "grounded", "speed")


@dataclass(frozen=True, slots=True)
class Body:
    health: float
    food: float
    air: float
    hurt: float
    grounded: float
    speed: float

    def vector(self):
        values = tuple(getattr(self, key) for key in SENSES)
        if not all(map(isfinite, values)):
            raise ValueError("신체 정보에 유효하지 않은 값이 있습니다")
        return tuple(max(0., min(1., v)) for v in values[:-1]) + (max(0., min(1., self.speed / 4)),)


@dataclass(frozen=True, slots=True)
class Observation:
    rgb: bytes
    previous_action: tuple[int, ...]

    def __post_init__(self):
        if type(self.rgb) is not bytes or len(self.rgb) != 96 * 96 * 3:
            raise ValueError("96×96 RGB 바이트 필요")
        if type(self.previous_action) is not tuple or any(
            type(x) is not int for x in self.previous_action
        ):
            raise TypeError("이전 행동은 정수 튜플이어야 합니다")
