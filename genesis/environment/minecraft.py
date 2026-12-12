import socket
from pathlib import Path

from .observation import Observation
from .protocol import HEADER, MAGIC, VERSION, STATE, receive, response

RGB_SIZE = 96 * 96 * 3


def exchange(sock, step, token, action):
    body = action.encode(token)
    sock.sendall(HEADER.pack(MAGIC, VERSION, 4, len(body), step) + body)
    telemetry = response(sock, step, 5, STATE.size + RGB_SIZE)
    if telemetry is None:
        raise RuntimeError("월드, 메뉴, 일시정지 또는 로딩 상태를 확인하세요")
    return Observation(receive(sock, RGB_SIZE), action.values()), telemetry


class Minecraft:
    def __init__(self, config, root: Path, lab=True):
        folder = root / "minecraft-mod/run"
        token = (folder / "lab" if lab else folder) / "genesis.token"
        self.token = token.read_bytes()
        self.address = ("127.0.0.1", config["lab_port" if lab else "port"])
        self.timeout = config["timeout"]
        self.step_id = 0

    def __enter__(self):
        self.sock = socket.create_connection(self.address, self.timeout)
        return self

    def __exit__(self, *args):
        self.sock.close()

    def step(self, action):
        self.step_id += 1
        return exchange(self.sock, self.step_id, self.token, action)
