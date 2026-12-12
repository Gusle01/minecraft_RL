import json
import unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import torch
from genesis.environment.journey import Journey
from genesis.environment.knowledge import Knowledge
from genesis.training.ppo import Agent


class JourneyTests(unittest.TestCase):
    def setUp(self):
        self.j = Journey()
        self.view = dict(mobs=[],drop=False,burning=False,ahead="air",water=False,
                         motion=[0,0,0],mining=0,transfer="",drops=[],pitch=0,heading=0,
                         wall=False,light=15)
        self.data = dict(scene=self.view,inventory={},held=0,target={})
        self.body = SimpleNamespace(food=1.,air=1.)
        self.action = [0]*10
        self.j.update(self.data,self.body,False,(),False,None)

    def step(self,events=()):
        self.j.update(self.data,self.body,False,events,False,self.action)
        return self.j.progress

    def advise(self,gui=False):
        rows = Knowledge().build({})
        guide = dict(goal="원목",hint="탐색")
        self.j.advise(guide,rows,self.data,self.body,False,gui)
        return rows,guide

    def test_pickup_and_no_farming(self):
        self.j.mining = "oak_log"
        self.step(["mine"])
        self.data["inventory"] = {"0":dict(id="minecraft:oak_log",count=1)}
        self.assertGreater(self.step(["get minecraft:oak_log"]),0)
        self.assertEqual(self.j.totals["pickup"],1)
        self.data["inventory"]["0"]["count"] = 0
        self.action[7] = 2
        self.assertLess(self.step(),0)
        self.data["inventory"]["0"]["count"] = 1
        self.action[7] = 0
        self.assertEqual(self.step(["get minecraft:oak_log"]),0)

    def test_transfer_and_drops(self):
        for purpose in ("collect","smelt","fuel","store","retrieve","wear"):
            self.view["transfer"] = purpose+" minecraft:test"
            rows,guide = self.advise(True)
            self.assertEqual(rows[1063,0],1)
            self.assertEqual(rows[1063,51],1)
        self.view.update(transfer="",drops=[dict(id="minecraft:oak_log",turn=0,distance=2)])
        rows,guide = self.advise()
        self.assertEqual(rows[1063,0],0)
        self.assertEqual(guide["goal"],"아이템 회수")

    def test_relative_memory(self):
        self.j.remember("원목",(0,0,8))
        self.view["motion"] = [0,0,2]
        self.step()
        self.assertEqual(self.advise()[1]["hint"],"기억한 위치로 이동")
        self.assertEqual(self.j.pos[2],2)
        self.j.new_life()
        self.assertIsNotNone(self.j.nearest("원목"))

    def test_duration_and_emergency(self):
        rows,guide = self.advise()
        self.assertGreater(rows[2,46],rows[2,47])
        self.data["target"] = dict(id="oak_log")
        guide.update(goal="원목",hint="조준 유지 및 채굴")
        self.j.advise(guide,rows,self.data,self.body,False,False)
        self.assertGreater(rows[2,47],rows[2,46])
        self.assertGreater(rows[1,41],0)
        self.view.update(mining=.5,water=True)
        guide.update(goal="산소 확보",hint="수면으로 상승")
        rows=Knowledge().build({})
        self.j.advise(guide,rows,self.data,self.body,False,False)
        self.assertEqual(guide["goal"],"산소 확보")

    def test_replay(self):
        cfg = json.loads((Path(__file__).resolve().parents[1]/"configs/default.json").read_text())["training"]
        cfg.update(device="cpu")
        agent = Agent(cfg)
        obs = dict(rgb=np.zeros((96,96,3),np.uint8),body=np.ones(6,np.float32),
                   previous=np.zeros(9,np.int64),knowledge=Knowledge().build({}))
        agent.act(obs,"train")
        agent.remember(1)
        agent.remember(-1)
        restored = Agent(cfg)
        restored.restore(agent.state())
        loss = restored.replay_loss()
        loss.backward()
        self.assertTrue(torch.isfinite(loss))
        self.assertEqual(len(restored.replay),2)
        self.assertFalse(restored.batch)
