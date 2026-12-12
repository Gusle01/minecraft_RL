import torch
from torch import nn
from torch.distributions import Categorical


class ItemPolicy(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.encode = nn.Sequential(nn.Linear(width, 48), nn.SiLU(), nn.Linear(48, 32))
        self.context = nn.Linear(32*4, 256)
        self.query = nn.Linear(128, 32)
        self.gate = nn.Linear(128, 5)

    def features(self, knowledge):
        keys = self.encode(knowledge)

        def pool(mask):
            weights = mask.float()
            return (keys*weights[...,None]).sum(1) / weights.sum(1,keepdim=True).clamp_min(1)

        owned = knowledge[:, :, 1].bool().clone()
        owned[:, :3] = False
        owned[:, 39:] = False
        possible = knowledge[:, :, 0].bool().clone()
        possible[:, :39] = False
        partial = (knowledge[:, :, 42:51].sum(-1) > 0)
        partial[:, :39] = False
        combined = torch.cat([keys[:,0], pool(owned), pool(possible), pool(partial)], 1)
        return self.context(combined), keys

    def choices(self, x, keys, allowed, random=False, preference=None):
        scores = (keys * self.query(x)[:,None]).sum(-1) / 32**.5
        gates = self.gate(x)
        if random:
            scores, gates = torch.zeros_like(scores), torch.zeros_like(gates)
        else:
            gates = gates + gates.new_tensor([0.,-2.8,-2.8,-3.,-2.])
        # 후보가 많아도 제작 또는 장착 자체의 확률을 늘리지 않는다.
        parts = []
        for index, (start,end) in enumerate(((0,1),(1,2),(2,3),(3,39),(39,None))):
            valid = allowed[:,start:end]
            cond = scores[:,start:end].masked_fill(~valid,-1e9).log_softmax(1)
            parts.append((cond + gates[:,index,None]).masked_fill(~valid,-1e9))
        logits = torch.cat(parts,1)
        if not random and preference is not None:
            logits = logits + preference * 6
        return Categorical(logits=logits)
