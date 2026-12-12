from dataclasses import dataclass
import torch
from torch.nn.utils import clip_grad_norm_
from genesis.brain.policy import Policy, likelihood
from genesis.brain.curiosity import RND


@dataclass
class Transition:
    image: torch.Tensor
    previous: torch.Tensor
    body: torch.Tensor
    action: torch.Tensor
    logp: torch.Tensor
    value: torch.Tensor
    reward: float
    done: bool
    following: torch.Tensor
    next_body: torch.Tensor


def advantages(batch, bootstrap, gamma, lam):
    trace = 0.
    result = []
    for item in reversed(batch):
        mask = float(not item.done)
        delta = item.reward + gamma * mask * bootstrap - item.value
        trace = delta + gamma * lam * mask * trace
        result.append(trace)
        bootstrap = item.value
    return torch.cat(result[::-1])


class Agent:
    def __init__(self, config):
        self.cfg = config
        self.device = torch.device(config["device"])
        self.policy = Policy(config["memory"]).to(self.device)
        self.rnd = RND().to(self.device)
        self.optimizer = torch.optim.Adam(self.policy.parameters(), lr=config["learning_rate"])
        self.predictor = torch.optim.Adam(self.rnd.predictor.parameters(), lr=config["rnd_rate"])
        self.hidden = None
        self.initial = None
        self.batch = []
        self.control_steps = 0

    @property
    def practicing(self):
        return self.control_steps < self.cfg["practice_steps"]

    def image(self, obs):
        return torch.as_tensor(obs["rgb"], device=self.device).permute(2, 0, 1)[None].float() / 255

    def inputs(self, obs):
        return (self.image(obs), torch.as_tensor(obs["previous"], device=self.device)[None],
                torch.as_tensor(obs["body"], device=self.device)[None])

    @torch.no_grad()
    def act(self, obs, mode):
        x, previous, body = self.inputs(obs)
        if not self.batch:
            self.initial = self.hidden
        heads, value, self.hidden = self.policy(x, previous, body, self.hidden)
        if mode == "random":
            heads = [torch.distributions.Categorical(logits=torch.zeros_like(h.logits)) for h in heads]
        action = torch.stack([h.sample() for h in heads], -1)
        self.current = (x, previous, body, action, likelihood(heads, action), value)
        return action[0].cpu().numpy(), [h.probs[0].tolist() for h in heads]

    @torch.no_grad()
    def record(self, obs, reward, done, train):
        x = self.image(obs)
        bonus = self.cfg["curiosity"] * self.rnd.novelty(x, train).item()
        if train:
            next_body = torch.as_tensor(obs["body"], device=self.device)[None]
            self.batch.append(Transition(*self.current, reward + bonus, done, x, next_body))
        if done:
            self.hidden = None
        return bonus

    def update(self, obs):
        cfg, data = self.cfg, self.batch
        with torch.no_grad():
            bootstrap = self.policy(*self.inputs(obs), self.hidden)[1]
            adv = advantages(data, bootstrap, cfg["gamma"], cfg["gae"])
            returns = adv + torch.cat([t.value for t in data])
            if adv.numel() > 1:
                adv = (adv - adv.mean()) / (adv.std(unbiased=False) + 1e-8)
        images, previous, body, actions, old, following, next_body = (
            torch.cat([getattr(t, name) for t in data])
            for name in ("image", "previous", "body", "action", "logp", "following", "next_body"))
        with torch.no_grad():
            target = torch.cat([self.rnd.target(following), next_body], 1)
        starts = [i+1 for i, t in enumerate(data[:-1]) if t.done]
        for _ in range(cfg["epochs"]):
            heads, values, context = self.policy(images, previous, body, self.initial, starts, auxiliary=True)
            forward, inverse = self.policy.control_loss(context, actions, target)
            ratio = (likelihood(heads, actions) - old).exp()
            clipped = ratio.clamp(1-cfg["clip"], 1+cfg["clip"])
            policy = -torch.minimum(adv * ratio, adv * clipped).mean()
            value = (values - returns).square().mean()
            entropy = sum(h.entropy() for h in heads).mean()
            loss = forward + inverse
            if not self.practicing:
                loss = policy + 0.5 * value - cfg["entropy"] * entropy + cfg["dynamics_weight"] * loss
            self.optimizer.zero_grad(set_to_none=True)
            loss.backward()
            clip_grad_norm_(self.policy.parameters(), 0.5, error_if_nonfinite=True)
            self.optimizer.step()
        rnd = self.rnd.error(following).mean()
        self.predictor.zero_grad(set_to_none=True)
        rnd.backward()
        clip_grad_norm_(self.rnd.predictor.parameters(), 1., error_if_nonfinite=True)
        self.predictor.step()
        self.control_steps += len(data)
        self.batch.clear()
        return dict(policy=policy.item(), value=value.item(), entropy=entropy.item(), rnd=rnd.item(),
                    forward=forward.item(), inverse=inverse.item(), control_steps=self.control_steps)

    def state(self):
        result = {k: getattr(self, k).state_dict() for k in ("policy", "optimizer", "rnd", "predictor")}
        result["control_steps"] = self.control_steps
        return result

    def restore(self, state, legacy=False):
        self.hidden = self.initial = None
        self.batch.clear()
        if legacy:
            old = state["policy"]
            merged = self.policy.state_dict()
            required = {k for k in merged if k.split(".")[0] in
                        ("vision", "memory", "project", "actor", "critic")}
            if set(old) != required:
                raise ValueError("기존 정책의 구조가 다릅니다")
            merged.update(old)
            group, = state["optimizer"]["param_groups"]
            ids = self.optimizer.state_dict()["param_groups"][0]["params"]
            if group["params"] != ids[:len(old)]:
                raise ValueError("기존 옵티마이저 순서가 다릅니다")
            optimizer = dict(state["optimizer"], param_groups=[dict(group, params=ids)])
            state = dict(state, policy=merged, optimizer=optimizer, control_steps=0)
        self.control_steps = state["control_steps"]
        for key in ("policy", "optimizer", "rnd", "predictor"):
            getattr(self, key).load_state_dict(state[key])
        self.optimizer.param_groups[0]["lr"] = self.cfg["learning_rate"]
        self.predictor.param_groups[0]["lr"] = self.cfg["rnd_rate"]
