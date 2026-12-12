import unittest

import torch

from genesis.brain.items import ItemPolicy
from genesis.environment.knowledge import Knowledge


class KnowledgeTest(unittest.TestCase):
    def test_actions(self):
        item = dict(id="wood", count=4, food=0, remaining=0, max=0, place=True,
                    fuel=300, hardness=2, tool="other")
        recipe = dict(out=item, width=2, table=True, ingredients=[["wood", "oak"]]*4)
        data = dict(catalog=[recipe], materials=[0], inventory={"0":item, "9":item},
                    target=dict(hardness=2), grid=2)
        book = Knowledge()
        rows = book.build(data)
        self.assertEqual(rows[:, 0].nonzero()[0].tolist(), [0, 1, 12])
        self.assertEqual(rows[39, 23], 1)
        self.assertAlmostEqual(rows[39, 42], 8/9)
        self.assertAlmostEqual(rows[0, 12], 300/20000)
        data.update(grid=3, ready=[0])
        x = torch.tensor(book.build(data, gui=True))[None]
        policy = ItemPolicy(x.shape[-1])
        _, keys = policy.features(x)
        choices = policy.choices(torch.zeros(1, 128), keys, x[..., 0].bool())
        self.assertEqual(choices.probs[0].nonzero().flatten().tolist(), [0, 39])
        (-choices.log_prob(torch.tensor([39]))).backward()
        self.assertGreater(policy.gate.bias.grad.abs().sum().item(), 0)
