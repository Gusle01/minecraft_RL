import unittest
from types import SimpleNamespace

import numpy as np
import torch
from torch.distributions import Categorical
from genesis.brain import commands
from genesis.environment.guide import Guide
from genesis.environment.knowledge import OPTIONS, WIDTH


class GuideTest(unittest.TestCase):
    def setUp(self):
        self.guide = Guide()
        self.view = dict(mobs=[],drop=False,ahead="air",floor="stone",water=False,
                         burning=False,entity=False,pitch=0,light=15,wall=False,
                         headroom=True,sights=[])
        self.data = dict(scene=self.view,inventory={},held=0,ready=[],grid=2)
        self.body = SimpleNamespace(food=1,air=1)

    def plan(self):
        rows = np.zeros((OPTIONS,WIDTH),np.float32)
        rows[:,0] = 1
        self.guide.plan(rows,self.data,self.body,False,False)
        return rows

    def test_mine_and_escape(self):
        self.data["target"] = dict(id="oak_log",suitable=True)
        self.assertGreater(self.plan()[1,41],0)
        self.view["floor"] = "lava"
        self.assertLess(self.plan()[1,33],0)
        self.view["water"] = True
        self.assertGreater(self.plan()[1,39],0)

    def test_craft_and_eat(self):
        self.data.update(catalog=[dict(out=dict(id="oak_planks"))],ready=[0])
        self.assertEqual(self.plan()[39,51],1)
        self.body.food = .5
        self.data["inventory"]["0"] = dict(id="apple",count=1,food=4,fuel=0)
        self.assertEqual(self.plan()[2,51],1)

    def test_surplus(self):
        self.data.update(catalog=[dict(out=dict(id="stick"))],ready=[0])
        self.data["inventory"]["0"] = dict(id="stick",count=4,food=0,fuel=100)
        self.assertLess(self.plan()[39,51],0)

    def test_stuck(self):
        for _ in range(33):
            self.plan()
        self.assertEqual(self.guide.resets,1)
        self.assertEqual(self.guide.goal,"다른 경로 탐색")

    def test_sparse_hotbar(self):
        mask = torch.tensor([commands.limits(7,False)])
        mask[:,-12:-3] = False
        mask[:,-4] = True
        heads = [Categorical(logits=torch.zeros(1,n)) for n in commands.DIMS]
        p = commands.restrict(heads,mask)[7].probs
        self.assertEqual(p[0,3:-1].sum(),0)
        self.assertGreater(p[0,-1],0)
