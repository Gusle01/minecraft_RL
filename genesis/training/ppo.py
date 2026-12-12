from dataclasses import dataclass
import torch
from torch.nn.utils import clip_grad_norm_
from genesis.brain import commands
from genesis.brain.policy import Policy, likelihood, encode
from genesis.brain.curiosity import RND


@dataclass
class Transition:
    image: torch.Tensor
    previous: torch.Tensor
    body: torch.Tensor
    knowledge: torch.Tensor
    mask: torch.Tensor
    action: torch.Tensor
    logp: torch.Tensor
    value: torch.Tensor
    reward: float
    done: bool
    following: torch.Tensor
    next_body: torch.Tensor
    outcomes: torch.Tensor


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
        self.replay = []

    @property
    def practicing(self):
        return self.control_steps < self.cfg["practice_steps"]

    def image(self, obs):
        return torch.as_tensor(obs["rgb"], device=self.device).permute(2, 0, 1)[None].float() / 255

    def inputs(self, obs, level=7):
        knowledge = torch.tensor(obs["knowledge"], device=self.device)[None]
        if level < 3:
            knowledge[:,1:,0] = 0
        elif level < 4:
            knowledge[:,39:,0] = 0
        return (self.image(obs), torch.as_tensor(obs["previous"], device=self.device)[None],
                torch.as_tensor(obs["body"], device=self.device)[None], knowledge)

    @torch.no_grad()
    def act(self, obs, mode, level=7, gui=False, baseline=False, use_items=True):
        self.level = level
        x, previous, body, knowledge = self.inputs(obs, level)
        if not self.batch:
            self.initial = self.hidden
        if use_items and not baseline:
            heads, value, self.hidden, choices = self.policy(
                x, previous, body, knowledge, self.hidden, with_items=True, random=mode=="random")
        else:
            heads, value, self.hidden = self.policy(x, previous, body, hidden=self.hidden)
            choices = torch.distributions.Categorical(probs=x.new_tensor([[1.]]))
        mask = torch.tensor([commands.limits(level, gui)], device=self.device)
        if use_items and not baseline and mode != "random" and not gui and obs["knowledge"][2,50]:
            mask[:,sum(commands.DIMS[:7])+3:sum(commands.DIMS[:8])] &= knowledge[:,3:12,0].bool()
        if not baseline:
            heads = commands.restrict(heads, mask, mode == "random")
        op = choices.sample()
        base = commands.sample(heads) if op.item() == 0 else torch.zeros_like(previous)
        action = torch.cat([base, op[:,None]], 1)
        logp = choices.log_prob(op) + (op == 0) * likelihood(heads, base)
        self.option_probs = torch.stack([choices.probs[0,i:j].sum() for i,j in
                             ((0,1),(1,2),(2,3),(3,39),(39,None))]).tolist()
        self.current = (x, previous, body, knowledge, mask, action, logp, value)
        probabilities = torch.cat([h.probs for h in heads],1).cpu().split(commands.DIMS,1)
        return action[0].cpu().numpy(), [p[0].tolist() for p in probabilities]

    @torch.no_grad()
    def record(self, obs, reward, done, train, outcomes=(False,)*9, allow_novelty=True):
        x = self.image(obs)
        bonus = self.cfg["curiosity"] * self.rnd.novelty(x, train).item() if allow_novelty else 0.
        if train:
            next_body = torch.as_tensor(obs["body"], device=self.device)[None]
            labels = torch.tensor([outcomes], device=self.device, dtype=torch.float32)
            self.batch.append(Transition(*self.current, reward + bonus, done, x, next_body, labels))
        if done:
            self.hidden = None
        return bonus

    def remember(self, outcome):
        if not outcome:
            return
        image, previous, body, knowledge, mask, action = self.current[:6]
        # 오래된 표본은 PPO 비율이나 가치 추정에 사용하지 않는다.
        tensors = ((image*255).round().byte(), previous, body, knowledge.half(), mask, action)
        self.replay.append((outcome, *(x.detach().cpu() for x in tensors)))
        self.replay = self.replay[-64:]

    def replay_loss(self):
        import random
        batch = random.sample(self.replay,min(4,len(self.replay)))
        sign = torch.tensor([r[0] for r in batch],device=self.device)
        image,previous,body,knowledge,mask,action = (
            torch.cat(t).to(self.device) for t in list(zip(*batch))[1:])
        heads,_,_,choices = self.policy(image.float()/255,previous,body,knowledge.float(),
            starts=range(1,len(batch)),with_items=True)
        heads = commands.restrict(heads,mask)
        op = action[:,9]
        logp = choices.log_prob(op)+(op==0)*likelihood(heads,action[:,:9])/9
        # 실패한 행동을 무한히 억제하지 않도록 확률에만 비용을 준다.
        return torch.where(sign>0,-logp,logp.exp()).mean()

    def update(self, obs):
        cfg, data = self.cfg, self.batch
        with torch.no_grad():
            bootstrap = self.policy(*self.inputs(obs, self.level), self.hidden)[1]
            adv = advantages(data, bootstrap, cfg["gamma"], cfg["gae"])
            returns = adv + torch.cat([t.value for t in data])
            if adv.numel() > 1:
                adv = (adv - adv.mean()) / (adv.std(unbiased=False) + 1e-8)
        images, previous, body, knowledge, masks, actions, old, following, next_body, labels = (
            torch.cat([getattr(t, name) for t in data])
            for name in ("image", "previous", "body", "knowledge", "mask", "action", "logp", "following", "next_body", "outcomes"))
        actions, ops = actions[:,:9], actions[:,9]
        with torch.no_grad():
            target = torch.cat([self.rnd.target(following), next_body], 1)
        starts = [i+1 for i, t in enumerate(data[:-1]) if t.done]
        for _ in range(cfg["epochs"]):
            heads, values, context, choices = self.policy(images, previous, body, knowledge, self.initial,
                                                         starts, auxiliary=True, with_items=True)
            heads = commands.restrict(heads, masks)
            predicted = self.policy.rules(torch.cat([context, encode(actions)], 1))
            rules = torch.nn.functional.binary_cross_entropy_with_logits(predicted, labels)
            forward, inverse = self.policy.control_loss(context, actions, target)
            logp = choices.log_prob(ops) + (ops == 0) * likelihood(heads, actions)
            ratio = (logp - old).exp()
            clipped = ratio.clamp(1-cfg["clip"], 1+cfg["clip"])
            policy = -torch.minimum(adv * ratio, adv * clipped).mean()
            value = (values - returns).square().mean()
            entropy = (choices.entropy() + choices.probs[:,0] * commands.entropy(heads)).mean()
            loss = forward + inverse + rules
            if not self.practicing:
                loss = policy + 0.5 * value - cfg["entropy"] * entropy + cfg["dynamics_weight"] * loss
            if self.replay and not self.practicing:
                loss = loss + .015*self.replay_loss()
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
        return dict(replay_size=len(self.replay), policy=policy.item(), value=value.item(), entropy=entropy.item(), rnd=rnd.item(), rules=rules.item(),
                    forward=forward.item(), inverse=inverse.item(), control_steps=self.control_steps)

    def state(self):
        result = {k: getattr(self, k).state_dict() for k in ("policy", "optimizer", "rnd", "predictor")}
        result["control_steps"] = self.control_steps
        result["replay"] = self.replay
        return result

    def restore(self, state, legacy=False, from_c=False, from_d=False):
        self.hidden = self.initial = None
        self.batch.clear()
        if legacy or from_c or from_d:
            old = state["policy"]
            merged = self.policy.state_dict()
            required = {k for k in merged if k.split(".")[0] in
                        ("vision", "memory", "project", "actor", "critic")}
            if from_c or from_d:
                required = {k for k in merged if not k.startswith("items.")
                            and not (from_c and k.startswith("rules."))}
            if set(old) != required:
                raise ValueError("기존 정책의 구조가 다릅니다")
            merged.update(old)
            group, = state["optimizer"]["param_groups"]
            ids = self.optimizer.state_dict()["param_groups"][0]["params"]
            if group["params"] != ids[:len(old)]:
                raise ValueError("기존 옵티마이저 순서가 다릅니다")
            optimizer = dict(state["optimizer"], param_groups=[dict(group, params=ids)])
            state = dict(state, policy=merged, optimizer=optimizer, control_steps=state.get("control_steps", 0))
        self.control_steps = state["control_steps"]
        self.replay = state.get("replay",[])[-64:]
        for key in ("policy", "optimizer", "rnd", "predictor"):
            getattr(self, key).load_state_dict(state[key])
        self.optimizer.param_groups[0]["lr"] = self.cfg["learning_rate"]
        self.predictor.param_groups[0]["lr"] = self.cfg["rnd_rate"]
