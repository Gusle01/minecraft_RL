import os
import random
import time
from pathlib import Path

import numpy as np
import torch

VERSION = "0.12.0"


def catalog(folder):
    return sorted((p.name for p in Path(folder).glob("genesis-*.pt") if p.is_file()), reverse=True)


def save(folder, agent, stats, config):
    folder.mkdir(exist_ok=True, parents=True)
    name = f"genesis-g-{time.time_ns()}-{stats['steps']:010}.pt"
    path = folder / name
    tmp = path.with_suffix(".tmp")
    state = np.random.get_state()
    payload = dict(version=VERSION, config=config, stats=stats, model=agent.state(),
                   torch_version=str(torch.__version__), cpu=torch.get_rng_state(),
                   cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
                   python=random.getstate(), numpy=(state[0], state[1].tolist(), *state[2:]))
    try:
        with tmp.open("wb") as stream:
            torch.save(payload, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    current = [n for n in catalog(folder) if n.startswith("genesis-g-")]
    for expired in current[max(1, config["training"]["keep"]):]:
        (folder / expired).unlink(missing_ok=True)
    return name


def load(folder, name):
    names = catalog(folder)
    if name == "latest" and names:
        name = names[0]
    if name not in names:
        raise ValueError("선택한 체크포인트가 없습니다")
    payload = torch.load(folder / name, map_location="cpu", weights_only=True)
    if payload["version"] == "0.7.0":
        payload["config"]["training"].update(practice_steps=32, dynamics_weight=0.1)
    elif payload["version"] not in ("0.8.0", "0.9.0", "0.10.0", "0.11.0", VERSION):
        raise ValueError("체크포인트 형식이 호환되지 않습니다")
    return payload


def restore_random(payload):
    random.setstate(payload["python"])
    np.random.set_state(payload["numpy"])
    torch.set_rng_state(payload["cpu"])
    if payload["cuda"] and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(payload["cuda"])
