import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from genesis.monitoring.hardware import Hardware
from genesis.training.trainer import Manager

ROOT = Path(__file__).resolve().parents[2]
manager = Manager(ROOT)
hardware = Hardware()


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    learning_rate: float = Field(gt=0, le=0.01)
    curiosity: float = Field(ge=0, le=1)
    entropy: float = Field(ge=0, le=0.1)
    rollout: int = Field(ge=8, le=256)
    save_every: int = Field(ge=8, le=1000000)
    keep: int = Field(ge=1, le=100)


class Command(BaseModel):
    op: Literal["train", "random", "evaluate", "amnesia", "pause", "resume", "save",
                "load", "stop", "emergency", "settings"]
    name: str = Field(default="", max_length=128)
    limit: int = Field(default=0, ge=0, le=100000000)
    settings: Settings | None = None


@asynccontextmanager
async def lifecycle(app):
    yield
    if manager.active():
        manager.stop.set()
        manager.worker.join(15)


app = FastAPI(lifespan=lifecycle, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/")
def index():
    return FileResponse(ROOT / "dashboard/index.html")


@app.get("/app.{suffix}")
def bundle(suffix: Literal["js", "css"]):
    return FileResponse(ROOT / f"dashboard/dist/app.{suffix}")


@app.get("/recipes")
def recipes():
    return manager.catalog


@app.get("/state")
def get_state():
    return {**manager.view(), "hardware": hardware.read()}


@app.get("/frame/{kind}")
def get_frame(kind: Literal["input", "game"]):
    with manager.lock:
        frame = manager.frames.get(kind)
    return Response(frame, 200 if frame else 204, media_type="image/png",
                    headers={"Cache-Control": "no-store"})


@app.get("/reports")
def reports():
    paths = sorted((ROOT / "logs/evaluations").glob("*.json"), reverse=True)
    rows = []
    for path in paths[:20]:
        try:
            rows.append(json.loads(path.read_text(encoding="utf8")))
        except (OSError, ValueError):
            continue
    return rows


@app.post("/command")
def command(body: Command, request: Request):
    if request.headers.get("X-Genesis") != "local":
        raise HTTPException(403, "로컬 제어 헤더 필요")
    if body.op == "settings" and not body.settings:
        raise HTTPException(422, "설정 누락")
    try:
        manager.command(body.op, body.name, body.settings.model_dump() if body.settings else None,
                        body.limit)
    except (ValueError, RuntimeError, OSError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}
