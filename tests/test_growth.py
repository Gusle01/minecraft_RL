import json
from pathlib import Path
import unittest

import torch
from torch.distributions import Categorical

from genesis.brain.commands import limits, restrict, entropy
from genesis.environment.gym_env import DIMS
from genesis.environment.protocol import RewardSignals, Telemetry
from genesis.monitoring.statistics import initial
from genesis.training.growth import Growth
from genesis.training.ppo import Agent

CFG = json.loads((Path(__file__).resolve().parents[1]/"configs/default.json").read_text())


def state(tick=1, x=0, events=(), gui=False):
    return Telemetry(tick, RewardSignals(20, 20, False), (x, 70, 1), gui, events)


def action(command=0, turn=0):
    return [0, 0, 0, 0, turn, 0, 0, command, 0]


class GrowthTests(unittest.TestCase):
    def test_category_mass(self):
        z = torch.zeros(3, sum(DIMS), requires_grad=True)
        heads = [Categorical(logits=v) for v in z.split(DIMS, -1)]
        masks = torch.tensor([limits(0, False), limits(7, False), limits(7, True)])
        constrained = restrict(heads, masks)
        p = constrained[7].probs
        self.assertEqual(p[0, 0], 1)
        self.assertLess(float(p[1, 3:].sum()), .05)
        self.assertEqual(p[2, 2:].sum(), 0)
        self.assertAlmostEqual(float(restrict(heads, masks, True)[7].probs[1, 3:].sum()), .25)
        entropy(constrained).mean().backward()
        self.assertTrue(torch.isfinite(z.grad).all())

    def test_unlocks(self):
        for level in range(8):
            mask = torch.tensor(limits(level, False)).split(DIMS)
            self.assertEqual(bool(mask[2][1]), level >= 1)
            self.assertEqual(bool(mask[3][1]), level >= 2)
            self.assertEqual(bool(mask[7][3]), level >= 3)
            self.assertEqual(bool(mask[7][1]), level >= 5)
            self.assertEqual(bool(mask[7][2]), level >= 7)
            gui = torch.tensor(limits(level, True)).split(DIMS)
            self.assertEqual(bool(gui[3][1]), level >= 5)
            self.assertEqual(bool(gui[3][2]), level >= 6)
        stats = initial()
        growth = Growth(dict(CFG["growth"], min_steps=[1]*7, max_steps=[2]*7), stats)
        growth.start(state())
        growth.step(state(), state(2, 9), action())
        self.assertEqual(growth.data["level"], 1)
        for i in range(20):
            growth.step(state(i), state(i+1), action())
        self.assertEqual(growth.data["level"], 7)

    def test_first_only(self):
        stats = initial()
        growth = Growth(CFG["growth"], stats)
        growth.start(state())
        events = ("mine","eat","get minecraft:sample","craft minecraft:new","mine")
        after = state(2, 25, events)
        self.assertAlmostEqual(growth.step(state(), after, action())["growth"], 7.05)
        reloaded = Growth(CFG["growth"], stats)
        reloaded.start(after)
        self.assertEqual(reloaded.step(after, after, action())["growth"], 0)
        self.assertEqual(reloaded.step(after, state(802,25), action())["growth"], 1)
        self.assertEqual(reloaded.step(state(802,25), state(900,25), action())["growth"], 0)

    def test_repetition_across_other_inputs(self):
        g = Growth(CFG["growth"], initial())
        g.start(state())
        g.step(state(), state(), action(3))
        self.assertEqual(g.step(state(),state(),action(9,2))["penalty"], -.01)
        g.step(state(),state(gui=True),action(1))
        self.assertEqual(g.step(state(gui=True),state(),action(1))["penalty"], 0)
        self.assertEqual(g.step(state(),state(gui=True),action(1,1))["penalty"], -.05)

    def test_c_upgrade(self):
        config = dict(CFG["training"], device="cpu")
        a = Agent(config)
        c = a.state()
        c["policy"] = {k:v for k,v in c["policy"].items() if not k.startswith(("rules.", "items."))}
        c["optimizer"]["param_groups"][0]["params"] = list(range(len(c["policy"])))
        c["control_steps"] = 1000
        b = Agent(config)
        b.restore(c, from_c=True)
        self.assertEqual(b.control_steps, 1000)
        self.assertTrue(all(torch.equal(v,b.policy.state_dict()[k]) for k,v in c["policy"].items()))
