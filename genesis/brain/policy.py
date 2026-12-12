import torch
from torch import nn
from torch.nn import functional as F
from torch.distributions import Categorical
from genesis.environment.gym_env import BASE_DIMS, DIMS
from genesis.environment.knowledge import WIDTH
from .items import ItemPolicy


def encode(actions):
    return torch.cat([F.one_hot(a, n) for a, n in zip(actions.T, DIMS)], 1).float()


def physical_features(body):
    hp, food, air, hurt, grounded, speed = body.unbind(1)
    airborne = 1 - grounded
    return torch.stack((hp, food, air, hurt, grounded, speed,
                        (hp <= 0).float(), (food <= 0).float(), (air <= 0).float(),
                        airborne * speed.square(), hurt * (1 - hp)), 1)


class Policy(nn.Module):
    def __init__(self, memory=True):
        super().__init__()
        self.vision = nn.Sequential(
            nn.Conv2d(3, 32, 8, 4), nn.ReLU(), nn.Conv2d(32, 64, 4, 2), nn.ReLU(),
            nn.Conv2d(64, 64, 3), nn.ReLU(), nn.Flatten(),
            nn.Linear(4096, 256), nn.ReLU())
        self.memory = nn.LSTM(256 + sum(BASE_DIMS), 128) if memory else None
        self.project = None if memory else nn.Linear(256 + sum(BASE_DIMS), 128)
        self.actor = nn.Linear(128, sum(BASE_DIMS))
        self.critic = nn.Linear(128, 1)
        # 0.7의 파라미터 순서와 크기를 유지해 Adam 상태까지 이어받는다.
        extra = sum(DIMS) - sum(BASE_DIMS)
        self.senses = nn.Sequential(nn.Linear(11 + extra, 64), nn.SiLU(), nn.Linear(64, 256))
        self.controls = nn.Linear(128, extra)
        self.dynamics = nn.Sequential(nn.Linear(128 + sum(DIMS), 128), nn.SiLU(), nn.Linear(128, 70))
        self.inverse = nn.Sequential(nn.Linear(128 + 70, 128), nn.SiLU(), nn.Linear(128, sum(DIMS)))
        self.rules = nn.Linear(128 + sum(DIMS), 9)
        self.items = ItemPolicy(WIDTH)

    def forward(self, images, previous, body, knowledge=None, hidden=None, starts=(), auxiliary=False,
                with_items=False, random=False):
        features = self.vision(images)
        if knowledge is not None:
            addition, keys = self.items.features(knowledge)
            features = features + addition
        base, extra = encode(previous).split([sum(BASE_DIMS), sum(DIMS)-sum(BASE_DIMS)], 1)
        context = self.senses(torch.cat([physical_features(body), extra], 1))
        x = torch.cat([features + context, base], 1)
        if self.memory is None:
            x = torch.tanh(self.project(x))
        else:
            # 에피소드 경계에서만 순환 상태를 끊는다.
            chunks = []
            offset = 0
            for end in (*starts, len(x)):
                if end > offset:
                    result, hidden = self.memory(x[offset:end, None], hidden)
                    chunks.append(result[:, 0])
                if end < len(x):
                    hidden = None
                offset = end
            x = torch.cat(chunks)
        logits = torch.cat([self.actor(x), self.controls(x)], 1)
        if knowledge is not None and not random:
            logits = logits + 6 * knowledge[:,1:3,32:51].flatten(1)[:,:sum(DIMS)]
        heads = [Categorical(logits=z) for z in logits.split(DIMS, -1)]
        if with_items:
            choices = self.items.choices(x, keys, knowledge[:,:,0].bool(), random, knowledge[:,:,51])
            return heads, self.critic(x).flatten(), x if auxiliary else hidden, choices
        if auxiliary:
            return heads, self.critic(x).flatten(), x
        return heads, self.critic(x).flatten(), hidden

    def control_loss(self, context, actions, target):
        predicted = self.dynamics(torch.cat([context, encode(actions)], 1))
        forward = F.mse_loss(predicted[:, :64], target[:, :64])
        forward = forward + F.mse_loss(predicted[:, 64:], target[:, 64:])
        logits = self.inverse(torch.cat([context, target], 1))
        inverse = sum(F.cross_entropy(z, a) for z, a in zip(logits.split(DIMS, 1), actions.T))
        return forward, inverse / len(DIMS)


def likelihood(heads, actions):
    return sum(head.log_prob(a) for head, a in zip(heads, actions.T))
