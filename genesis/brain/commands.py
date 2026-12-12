"""C 모델의 로짓을 유지하며 추가 명령과 슬롯 번호를 조건부로 선택한다."""
import math
import torch
from torch.distributions import Categorical
from genesis.environment.gym_env import DIMS


def limits(level, gui):
    # 이동 2축, 점프, 클릭, 시점 2축, 자세, 추가 명령, 지속 시간
    permitted = [3, 3, 2 if level >= 1 else 1, 3 if level >= 2 else 1, 3, 3,
                 3 if level >= 4 else 2 if level >= 1 else 1, 12, 3 if level >= 2 else 1]
    if gui:
        permitted = [1, 1, 1, 3 if level >= 6 else 2 if level >= 5 else 1, 3, 3, 1, 2, 1]
    mask = [[i < count for i in range(n)] for count, n in zip(permitted, DIMS)]
    if not gui:
        mask[7] = [True, level >= 5, level >= 7] + [level >= 3]*9
    return [allowed for group in mask for allowed in group]


def restrict(heads, masks, random=False):
    result = []
    for index, (head, mask) in enumerate(zip(heads, masks.split(DIMS, -1))):
        z = torch.zeros_like(head.logits) if random else head.logits
        if index == 7:
            slots = z[:, 3:]
            # 슬롯 수가 명령의 사전 확률을 증폭하지 않도록 한 범주로 통합한다.
            category = torch.cat([z[:, :3], slots.mean(1, keepdim=True)], 1)
            if not random:
                # 일반 조작이 기본이고, 특수 명령은 간헐적으로 선택한다.
                bias = z.new_tensor([0., -3.5, -4.5, -3.])
                category = category + bias
                category[:, 1] += (~masks[:, 1]).float() * 2.5
            category = category.masked_fill(~torch.cat([mask[:,:3], mask[:,3:].any(1,keepdim=True)],1), -1e9)
            slot_logp = slots.masked_fill(~mask[:,3:],-1e9).log_softmax(-1)
            z = torch.cat([category[:, :3], category[:, 3:] + slot_logp], 1)
        result.append(Categorical(logits=z.masked_fill(~mask, -1e9)))
    return result


def sample(heads):
    actions = []
    for i, head in enumerate(heads):
        if i != 7:
            actions.append(head.sample())
            continue
        p = head.probs
        branch = Categorical(probs=torch.cat([p[:, :3], p[:, 3:].sum(1, keepdim=True)], 1)).sample()
        if branch.item() == 3:
            branch = 3 + Categorical(probs=p[:, 3:]).sample()
        actions.append(branch)
    return torch.stack(actions, -1)


def entropy(heads):
    # 슬롯 번호 탐색이 명령 자체를 반복하도록 유도하지 않는다.
    cmd = heads[7]
    count = cmd.probs[:, 3:].sum(1)
    return sum(h.entropy() for h in heads) - count * math.log(9)
