from dataclasses import dataclass
from struct import Struct

HEADER = Struct(">4sBBHq")
STATE = Struct(">qfi?ddd")
MAGIC = b"GEN1"
VERSION = 1


@dataclass(frozen=True, slots=True)
class RewardSignals:
    health: float
    hunger: int
    dead: bool


@dataclass(frozen=True, slots=True)
class Telemetry:
    tick: int
    reward: RewardSignals
    position: tuple[float, float, float]


def receive(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError("응답 도중 연결 종료")
        data.extend(chunk)
    return data


def query(sock, step):
    sock.sendall(HEADER.pack(MAGIC, VERSION, 1, 0, step))
    magic, version, kind, size, reply = HEADER.unpack(receive(sock, HEADER.size))
    if (magic, version, reply) != (MAGIC, VERSION, step):
        raise ValueError("프로토콜 또는 스텝 불일치")
    if (kind, size) == (3, 0):
        return None
    if (kind, size) != (2, STATE.size):
        raise ValueError("응답 종류 또는 길이 오류")
    tick, health, hunger, dead, x, y, z = STATE.unpack(receive(sock, size))
    return Telemetry(tick, RewardSignals(health, hunger, dead), (x, y, z))
