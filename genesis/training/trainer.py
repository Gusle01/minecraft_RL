import io
import json
import logging
import random
import threading
import time
from collections import deque
from copy import deepcopy

import numpy as np
from PIL import Image
import torch
from torch.utils.tensorboard import SummaryWriter

from genesis.environment.gym_env import SurvivalEnv, LABELS
from genesis.monitoring.statistics import Tracker, initial
from . import checkpoint
from .ppo import Agent
from .power import SleepGuard
from .growth import Growth, LEVELS, outcomes
from genesis.environment.knowledge import label


def png(rgb, size):
    stream = io.BytesIO()
    Image.frombytes("RGB", size, rgb).save(stream, format="PNG", compress_level=1)
    return stream.getvalue()


class Manager:
    def __init__(self, root, factory=SurvivalEnv):
        self.root = root
        self.folder = root / "checkpoints"
        self.config = json.loads((root / "configs/default.json").read_text(encoding="utf8"))
        self.factory = factory
        self.lock = threading.RLock()
        self.worker = None
        self.status = "대기"
        names = checkpoint.catalog(self.folder)
        self.selected = names[0] if names else ""
        self.mode = ""
        self.error = ""
        self.metrics = {}
        self.catalog = []
        self.history = deque(maxlen=240)
        self.frames = {}
        self.stop = threading.Event()
        self.pause = threading.Event()
        self.emergency = threading.Event()
        self.manual = threading.Event()
        self.power = SleepGuard()
        if self.selected:
            try:
                self.command("load", self.selected)
            except Exception as exc:
                self.error = f"최신 저장 파일 확인 필요: {exc}"

    def active(self):
        return self.worker is not None and self.worker.is_alive()

    def view(self):
        with self.lock:
            return dict(status=self.status, active=self.active(), mode=self.mode,
                        sleep_guard=self.power.status,
                        error=self.error, metrics=dict(self.metrics), history=list(self.history),
                        labels=LABELS, selected=self.selected, files=checkpoint.catalog(self.folder),
                        training=self.config["training"].copy(), saving=self.manual.is_set())

    def command(self, op, name="", settings=None, limit=0):
        with self.lock:
            if op in ("pause", "resume", "stop", "emergency", "save"):
                if not self.active():
                    raise ValueError("실행 중인 작업이 없습니다")
                if op == "pause":
                    self.pause.set()
                if op == "resume":
                    self.pause.clear()
                if op == "save":
                    if self.mode != "train":
                        raise ValueError("학습 중에만 저장할 수 있습니다")
                    self.manual.set()
                if op in ("stop", "emergency"):
                    if op == "emergency":
                        self.emergency.set()
                    self.stop.set()
                return
            if self.active():
                raise ValueError("현재 작업을 먼저 종료하세요")
            if op == "load":
                data = checkpoint.load(self.folder, name)
                self.selected = checkpoint.catalog(self.folder)[0] if name == "latest" else name
                self.config = {**self.config, **data["config"]}
                self.metrics = {k:v for k,v in data["stats"].items() if k not in ("lives","growth")}
                saved_growth = data["stats"].get("growth")
                if saved_growth:
                    self.metrics.update(level=saved_growth["level"], level_name=LEVELS[saved_growth["level"]],
                                        promotion=saved_growth["reason"], recent=saved_growth["recent"],
                                        level_steps=saved_growth["age"])
                self.history.clear()
                self.frames.clear()
                self.mode = ""
                self.status, self.error = "불러옴", ""
                return
            if op == "settings":
                self.config["training"].update(settings)
                return
            if op not in ("train", "evaluate", "random", "amnesia"):
                raise ValueError("지원하지 않는 명령")
            for event in (self.stop, self.pause, self.emergency, self.manual):
                event.clear()
            self.mode, self.status, self.error = op, "준비 중", ""
            self.metrics, self.frames = {}, {}
            self.history.clear()
            self.worker = threading.Thread(target=self.run, args=(limit,), daemon=True)
            self.worker.start()

    def run(self, limit):
        env = writer = None
        try:
            cfg = deepcopy(self.config)
            params = cfg["training"]
            train = self.mode == "train"
            if train:
                self.power.set_active(True)
            seed = params["seed"]
            torch.set_num_threads(4)
            random.seed(seed)
            np.random.seed(seed)
            torch.manual_seed(seed)
            agent = Agent(params)
            stats = initial()
            source = self.selected if self.mode != "random" else ""
            baseline = False
            use_items = True
            guided = advanced = self.mode != "random"
            evaluation_level = 7
            if source:
                payload = checkpoint.load(self.folder, source)
                if params["memory"] != payload["config"]["training"]["memory"]:
                    raise ValueError("체크포인트와 기억 설정이 다릅니다")
                from_c = payload["version"] == "0.8.0"
                agent.restore(payload["model"], legacy=payload["version"] == "0.7.0", from_c=from_c,
                              from_d=payload["version"] == "0.9.0")
                advanced = train or payload["version"] == checkpoint.VERSION
                guided = advanced or payload["version"]=="0.11.0"
                use_items = guided or payload["version"] == "0.10.0"
                baseline = from_c and not train
                evaluation_level = payload["stats"].get("growth", {}).get("level", 7)
                if train:
                    stats = payload["stats"]
                    checkpoint.restore_random(payload)
                del payload
            agent.policy.train(train)
            tracker = Tracker(stats)
            growth = Growth(cfg["growth"], stats, train)
            if not train:
                growth.data["level"] = evaluation_level
            env = self.factory(cfg, self.root)
            env.guided = guided
            env.advanced = advanced
            if train:
                writer = SummaryWriter(str(self.root / "logs/tensorboard" / str(time.time_ns())))
            obs, _ = env.reset(seed=seed)
            growth.start(env.state)
            last_save = stats["steps"]
            count, elapsed = 0, 0.
            losses = {}
            paused = False
            self.status = "실행 중"

            def store():
                nonlocal last_save
                self.selected = checkpoint.save(self.folder, agent, stats, cfg)
                last_save = stats["steps"]
                self.manual.clear()

            while not self.stop.is_set() and (not limit or count < limit):
                if self.pause.is_set():
                    if not paused:
                        if train and agent.batch:
                            losses = agent.update(obs)
                            stats["updates"] += 1
                            with self.lock:
                                self.metrics.update(losses, updates=stats["updates"])
                        env.close()
                        if train:
                            self.power.set_active(False)
                        agent.hidden = None
                        paused = True
                        self.status = "일시정지"
                    if self.manual.is_set():
                        store()
                    self.stop.wait(0.1)
                    continue
                if paused:
                    if train:
                        self.power.set_active(True)
                    obs, _ = env.reset()
                    growth.start(env.state)
                    paused = False
                    self.status = "실행 중"
                start = time.perf_counter()
                before = env.state
                if self.mode == "amnesia":
                    agent.hidden = None
                action, probabilities = agent.act(obs, self.mode, growth.data["level"], before.gui,
                                                   baseline, use_items)
                recommendation = env.guide.summary
                choice = label(int(action[9]), getattr(env.game, "knowledge", {}))
                if self.stop.is_set():
                    break
                bridge_start = time.perf_counter()
                obs, reward, done, _, _ = env.step(action)
                bridge_ms = (time.perf_counter()-bridge_start)*1000
                if self.emergency.is_set():
                    break
                progress = growth.step(before, env.state, action)
                extra = progress["growth"] + progress["penalty"] + env.journey.progress
                if train and advanced:
                    agent.remember(env.journey.outcome)
                eligible = not (before.gui or env.state.gui or action[7] != 0 or action[9] != 0)
                bonus = agent.record(obs, reward + extra, done, train,
                                     outcomes(before, env.state), eligible)
                count += 1
                stats["steps"] += 1
                info = tracker.observe(before, env.state, tuple(action))
                info.update(progress)
                if count==1 or start-last_frame>=.35 or done:
                    last_frame = start
                    inputs = png(obs["rgb"].tobytes(), (96, 96))
                    wide = png(env.wide, (144, 81))
                end_practice = agent.practicing and agent.control_steps + len(agent.batch) >= params["practice_steps"]
                if train and (len(agent.batch) >= params["rollout"] or self.manual.is_set() or end_practice):
                    losses = agent.update(obs)
                    stats["updates"] += 1
                dt = max(1e-6, time.perf_counter() - start)
                elapsed += dt
                stats["seconds"] += dt
                point = dict(step=stats["steps"], survival=reward, curiosity=bonus, total=reward+bonus+extra)
                with self.lock:
                    self.frames = {"input": inputs, "game": wide}
                    self.history.append({**point, "area":info["area"], "life":info["life"],
                                         "growth":progress["growth"], "penalty":progress["penalty"],
                                         "distance":info["distance"], "repeat":info["repeat"]})
                    self.catalog = env.book.catalog or []
                    self.metrics = dict(**point, **info, **losses, steps=stats["steps"],
                        level_name=LEVELS[progress["level"]], recent=growth.data["recent"],
                        promotion=growth.data["reason"], baseline=baseline,
                        seconds=stats["seconds"], updates=stats["updates"], fps=count/elapsed,
                        action=action[:9].tolist(), probs=probabilities, tick=env.state.tick,
                        knowledge=env.book.summary, operation=choice, option_probs=agent.option_probs,
                        use_items=use_items, guide=recommendation, bridge_ms=bridge_ms, advanced=advanced,
                        body=obs["body"].tolist(), practicing=train and agent.practicing)
                if writer:
                    for key, value in {**point, **losses, **info}.items():
                        writer.add_scalar(key, value, stats["steps"])
                    if not agent.batch and (self.manual.is_set() or stats["steps"]-last_save >= params["save_every"]):
                        store()
                if done and not self.stop.is_set() and (not limit or count < limit):
                    obs, _ = env.reset()
                    growth.start(env.state)
            if not self.emergency.is_set():
                if train:
                    if agent.batch:
                        losses = agent.update(obs)
                        stats["updates"] += 1
                        with self.lock:
                            self.metrics.update(losses, updates=stats["updates"])
                    if stats["steps"] > last_save or self.manual.is_set():
                        store()
                elif count:
                    report = dict(mode=self.mode, source=source, metrics=self.metrics, lives=stats["lives"])
                    folder = self.root / "logs/evaluations"
                    folder.mkdir(exist_ok=True, parents=True)
                    (folder / f"{time.time_ns()}.json").write_text(json.dumps(report), encoding="utf8")
            self.status = "긴급 정지" if self.emergency.is_set() else "종료"
        except Exception as exc:
            logging.exception("실행 실패")
            self.status = "오류"
            self.error = str(exc)
        finally:
            self.power.set_active(False)
            if env:
                env.close()
            if writer:
                writer.close()
            self.manual.clear()
