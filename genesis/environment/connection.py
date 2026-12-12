import logging
import socket
import time
from contextlib import ExitStack

from .protocol import query


def monitor(config, count):
    address = ("127.0.0.1", config["port"])
    with ExitStack() as connections:
        sock = None
        for step in range(count):
            for attempt in range(config["attempts"]):
                try:
                    if sock is None:
                        sock = connections.enter_context(
                            socket.create_connection(address, config["timeout"])
                        )
                    state = query(sock, step)
                    break
                except OSError as error:
                    connections.close()
                    sock = None
                    if attempt + 1 == config["attempts"]:
                        raise
                    logging.warning("재접속 대기 %s", error)
                    time.sleep(0.5)
            yield step, state
            if step + 1 < count:
                time.sleep(1 / config["hz"])
