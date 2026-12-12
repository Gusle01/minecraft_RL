import socket
import json
from struct import Struct
from dataclasses import replace
from pathlib import Path

from .observation import Observation, BODY, Body
from .protocol import HEADER, MAGIC, VERSION, STATE, receive, response

RGB_SIZE = 96 * 96 * 3


def exchange(sock, step, token, action, preview=False, knowledge=None):
    body = action.encode(token, extended=preview)
    if knowledge is not None:
        if not preview or not 0 <= action.operation <= 65535:
            raise ValueError("E 방식 요청 오류")
        body += Struct(">H").pack(action.operation)
    elif action.operation:
        raise ValueError("E 방식 연결 필요")
    kind = 12 if knowledge is not None else 10 if preview else 4
    sock.sendall(HEADER.pack(MAGIC, VERSION, kind, len(body), step) + body)
    wide = 144 * 81 * 3
    extra = wide + BODY.size + 2048 if preview else 0
    telemetry = response(sock, step, kind + 1, STATE.size + RGB_SIZE + extra)
    if telemetry is None:
        raise RuntimeError("월드, 메뉴, 일시정지 또는 로딩 상태를 확인하세요")
    obs = Observation(receive(sock, RGB_SIZE), action.values())
    if not preview:
        return obs, telemetry
    screen = receive(sock, wide)
    senses = Body(*BODY.unpack(receive(sock, BODY.size)))
    packet = receive(sock, 2048)
    events = tuple(packet[1:].rstrip(b"\0").decode("utf8").splitlines())
    flags = packet[0]
    if knowledge is not None:
        size = int.from_bytes(receive(sock, 4), "big")
        if not 0 < size <= 4194304:
            raise ValueError("제작 정보 길이 오류")
        snapshot = json.loads(receive(sock, size))
        if "catalog" not in snapshot and "catalog" in knowledge:
            snapshot["catalog"] = knowledge["catalog"]
        knowledge.clear()
        knowledge.update(snapshot)
    return obs, replace(telemetry, gui=bool(flags & 1), events=events,
                        night=bool(flags & 2), tool=bool(flags & 4)), screen, senses


class Minecraft:
    def __init__(self, config, root: Path, lab=True):
        folder = root / "minecraft-mod/run"
        token = (folder / "lab" if lab else folder) / "genesis.token"
        self.token = token.read_bytes()
        self.address = ("127.0.0.1", config["lab_port" if lab else "port"])
        self.timeout = config["timeout"]
        self.step_id = 0
        self.knowledge = {}

    def __enter__(self):
        self.sock = socket.create_connection(self.address, self.timeout)
        return self

    def __exit__(self, *args):
        self.sock.close()

    def step(self, action, preview=False):
        self.step_id += 1
        return exchange(self.sock, self.step_id, self.token, action, preview,
                        self.knowledge if preview else None)
