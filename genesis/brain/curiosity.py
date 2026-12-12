import torch
from torch import nn


def encoder():
    return nn.Sequential(nn.AvgPool2d(2), nn.Conv2d(3, 16, 5, 3), nn.LeakyReLU(),
                         nn.Conv2d(16, 32, 3, 2), nn.LeakyReLU(), nn.Flatten(),
                         nn.Linear(32 * 7 * 7, 64))


class RND(nn.Module):
    def __init__(self):
        super().__init__()
        self.target = encoder().requires_grad_(False)
        self.predictor = encoder()
        self.register_buffer("squares", torch.tensor(0., dtype=torch.float64))
        self.register_buffer("count", torch.tensor(0, dtype=torch.long))

    def error(self, x):
        return (self.predictor(x) - self.target(x)).square().mean(-1)

    @torch.no_grad()
    def novelty(self, x, update):
        error = self.error(x)
        if update:
            self.squares.add_(error.double().square().sum())
            self.count.add_(error.numel())
        scale = (self.squares / self.count.clamp(min=1)).sqrt().clamp(min=1e-6)
        return (error / scale).clamp(max=5)
