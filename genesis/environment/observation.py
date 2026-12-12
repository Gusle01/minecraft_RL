from dataclasses import dataclass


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
