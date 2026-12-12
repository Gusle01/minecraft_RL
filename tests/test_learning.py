import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from genesis.environment.gym_env import SurvivalEnv, observe, survival
from genesis.environment.observation import Observation
from genesis.environment.protocol import RewardSignals, Telemetry
from genesis.training.ppo import Agent, advantages
from genesis.training import checkpoint
from genesis.training.trainer import Manager
from genesis.monitoring.statistics import initial

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "configs/default.json").read_text())
CONFIG["training"].update(device="cpu", rollout=4, epochs=2)


class Fake:
    def __init__(self):
        self.tick = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def step(self, action, preview):
        self.tick += 1
        dead = self.tick % 5 == 0
        frame = Observation(bytes([self.tick % 255])*27648, action.values())
        info = Telemetry(self.tick, RewardSignals(0 if dead else 20, 10, dead), (0, 0, self.tick))
        return frame, info, bytes(34992)


class LearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)

    def test_env(self):
        env = SurvivalEnv(CONFIG, ROOT, Fake())
        first, _ = env.reset()
        self.assertTrue(env.observation_space.contains(first))
        self.assertEqual(set(first), {"rgb", "previous"})
        before = env.state
        after = Telemetry(21, RewardSignals(19, 0, False), (999, 20, -999))
        self.assertAlmostEqual(survival(before, after, CONFIG["reward"]), -0.49)
        after = Telemetry(21, RewardSignals(0, 0, True), (0, 0, 0))
        self.assertAlmostEqual(survival(before, after, CONFIG["reward"]), -19.99)
        for _ in range(4):
            obs, _, done, _, info = env.step(env.action_space.sample())
            self.assertTrue(env.observation_space.contains(obs))
            self.assertEqual(info, {})
        self.assertTrue(done)
        self.assertFalse(env.reset()[0]["previous"].any())
        env.close()

    def test_terminal(self):
        batch = [SimpleNamespace(done=d, reward=r, value=torch.zeros(1))
                 for d, r in [(False, 1), (True, 2), (False, 5)]]
        self.assertEqual(advantages(batch, torch.ones(1), 1, 1).tolist(), [3, 2, 6])

    def test_policy_cannot_see_telemetry(self):
        class DifferentWorld(Fake):
            def step(self, action, preview):
                frame, state, wide = super().step(action, preview)
                return frame, Telemetry(state.tick+10, RewardSignals(8, 2, False),
                                        (-500, 200, 12)), bytes([1])*len(wide)
        agent = Agent(CONFIG["training"])
        predictions = []
        for transport in (Fake(), DifferentWorld()):
            env = SurvivalEnv(CONFIG, ROOT, transport)
            env.reset()
            obs = env.step(np.array([1, 0, 1, 0, 2, 0]))[0]
            with torch.no_grad():
                heads, value, _ = agent.policy(*agent.inputs(obs))
                predictions.append(torch.cat([value, *(h.logits.flatten() for h in heads)]))
            env.close()
        self.assertTrue(torch.equal(*predictions))

    def test_memory_and_novelty(self):
        agent = Agent(CONFIG["training"])
        frame = Observation(bytes([128])*27648, ())
        obs = observe(frame, [0]*6)
        agent.act(obs, "train")
        self.assertIsNotNone(agent.hidden)
        agent.record(obs, 0, True, True)
        self.assertIsNone(agent.hidden)
        image = agent.image(obs)
        frozen = copy.deepcopy(agent.rnd.target.state_dict())
        first = agent.rnd.error(image).item()
        for _ in range(20):
            agent.predictor.zero_grad()
            agent.rnd.error(image).mean().backward()
            agent.predictor.step()
        self.assertLess(agent.rnd.error(image).item(), first)
        self.assertTrue(all(torch.equal(v, frozen[k]) for k,v in agent.rnd.target.state_dict().items()))
        agent = Agent(dict(CONFIG["training"], memory=False))
        agent.act(obs, "evaluate")
        self.assertIsNone(agent.hidden)

    def test_save_rng_and_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            config = copy.deepcopy(CONFIG)
            config["training"]["keep"] = 1
            agent = Agent(config["training"])
            checkpoint.save(folder, agent, initial(), config)
            checkpoint.save(folder, agent, initial(), config)
            self.assertEqual(len(checkpoint.catalog(folder)), 1)
            expected = torch.rand(2)
            payload = checkpoint.load(folder, "latest")
            checkpoint.restore_random(payload)
            self.assertTrue(torch.equal(expected, torch.rand(2)))
            with self.assertRaises(ValueError):
                checkpoint.load(folder, "../bad.pt")

    def test_resume_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"configs").mkdir()
            (root/"configs/default.json").write_text(json.dumps(CONFIG))
            manager = Manager(root, lambda cfg, r: SurvivalEnv(cfg, r, Fake()))
            for mode in ("train", "evaluate", "amnesia", "random", "train"):
                manager.command(mode, limit=8)
                manager.worker.join(30)
                self.assertFalse(manager.active())
                self.assertFalse(manager.error, manager.error)
                if mode != "train":
                    self.assertEqual(len(checkpoint.catalog(manager.folder)), 1)
            data = checkpoint.load(manager.folder, "latest")
            self.assertEqual(data["stats"]["steps"], 16)
            self.assertEqual(data["stats"]["updates"], 4)
            self.assertEqual(data["model"]["rnd"]["count"].item(), 16)
            self.assertTrue(data["model"]["optimizer"]["state"])
            self.assertTrue(data["model"]["predictor"]["state"])
