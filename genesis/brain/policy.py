import torch
from torch import nn
from torch.nn import functional as F
from torch.distributions import Categorical
from genesis.environment.gym_env import DIMS


class Policy(nn.Module):
    def __init__(self, memory=True):
        super().__init__()
        self.vision = nn.Sequential(
            nn.Conv2d(3, 32, 8, 4), nn.ReLU(), nn.Conv2d(32, 64, 4, 2), nn.ReLU(),
            nn.Conv2d(64, 64, 3), nn.ReLU(), nn.Flatten(),
            nn.Linear(4096, 256), nn.ReLU())
        self.memory = nn.LSTM(256 + sum(DIMS), 128) if memory else None
        self.project = None if memory else nn.Linear(256 + sum(DIMS), 128)
        self.actor = nn.Linear(128, sum(DIMS))
        self.critic = nn.Linear(128, 1)

    def forward(self, images, previous, hidden=None, starts=()):
        features = self.vision(images)
        encoded = [F.one_hot(a, n) for a, n in zip(previous.T, DIMS)]
        x = torch.cat([features, *encoded], 1)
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
        heads = [Categorical(logits=z) for z in self.actor(x).split(DIMS, -1)]
        return heads, self.critic(x).flatten(), hidden


def likelihood(heads, actions):
    return sum(head.log_prob(a) for head, a in zip(heads, actions.T))
