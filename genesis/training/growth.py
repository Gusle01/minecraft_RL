import math

LEVELS = ("기본 이동", "탐험", "블록 상호작용", "자원 수집", "생존", "인벤토리", "제작", "자율 생존")


def outcomes(before, after):
    # 행동 후 예측 오차 계산에만 사용한다.
    events = after.events
    return ("mine" in events, any(s.startswith("get ") for s in events),
            any(s.startswith("craft ") for s in events), "eat" in events,
            after.reward.hunger > before.reward.hunger,
            after.reward.health < before.reward.health, after.night, after.tool, after.reward.dead)


class Growth:
    def __init__(self, config, stats, train=True):
        self.cfg = config
        self.train = train
        self.data = stats.setdefault("growth", dict(level=0, age=0, seen=[], regions=[],
            best=max(stats["lives"], default=0.), recent=[], reason="시작", walked=0., clicks=0))
        self.seen = set(self.data["seen"])
        self.regions = set(self.data["regions"])
        self.slot = self.bag = -1000000
        self.count = self.slots = self.bags = self.repeats = self.menu = 0
        self.life = 0.
        self.recorded = False

    def region(self, state):
        x, _, z = state.position
        size = self.cfg["region_size"]
        return f"{math.floor(x / size)},{math.floor(z / size)}"

    def start(self, state):
        key = self.region(state)
        if key not in self.regions:
            self.regions.add(key)
            self.data["regions"].append(key)
        self.slot = self.bag = -1000000

    def advance(self):
        d = self.data
        level = d["level"]
        if not self.train or level >= 7:
            return
        criteria = [d["walked"] >= 8, len(self.regions) >= 2, "mine" in self.seen,
                    any(k.startswith("get ") for k in self.seen), "eat" in self.seen,
                    d["clicks"] >= 4, any(k.startswith("craft ") for k in self.seen)]
        if d["age"] < self.cfg["min_steps"][level]:
            return
        if criteria[level] or d["age"] >= self.cfg["max_steps"][level]:
            d.update(level=level+1, age=0, walked=0., clicks=0,
                     reason="경험 기준 충족" if criteria[level] else "연습 한도 도달")

    def step(self, before, after, action):
        self.count += 1
        d, cfg = self.data, self.cfg
        d["age"] += 1
        d["walked"] += math.dist(before.position, after.position)
        self.life += max(0, after.tick - before.tick) / 20
        self.menu += int(before.gui)
        command = int(action[7])
        d["clicks"] += int(before.gui and command == 0 and action[3] != 0)
        bonus = penalty = 0.
        entries = []
        equip = len(action) > 9 and 3 <= action[9] < 39
        if (command >= 3 or equip) and not before.gui:
            self.slots += 1
            if self.count - self.slot <= cfg["repeat_window"]:
                penalty = cfg["repeat_slot"]
            self.slot = self.count
        if command == 1 and not before.gui:
            self.bags += 1
            if self.count - self.bag <= cfg["repeat_window"]:
                penalty = cfg["repeat_bag"]
            self.bag = self.count
        self.repeats += int(penalty < 0)
        region = self.region(after)
        if region not in self.regions and not after.reward.dead:
            self.regions.add(region)
            d["regions"].append(region)
            bonus += cfg["region"]
            entries.append("새 지역")
        for event in after.events:
            if event in self.seen:
                continue
            kind, _, item = event.partition(" ")
            if kind in ("get", "craft") and item:
                key = "item" if kind == "get" else "craft"
                entries.append(("획득 " if kind == "get" else "제작 ") + item)
            elif event in ("mine", "eat"):
                key = "mined" if kind == "mine" else "food"
                entries.append("첫 블록 파괴" if kind == "mine" else "첫 섭취")
            else:
                continue
            self.seen.add(event)
            d["seen"].append(event)
            bonus += cfg[key]
        if not self.recorded and self.life >= d["best"] + cfg["record_margin"] and not after.reward.dead:
            self.recorded = True
            bonus += cfg["best"]
            entries.append("생존 기록 경신")
        d["best"] = max(d["best"], self.life) if self.recorded or after.reward.dead else d["best"]
        if after.reward.dead:
            self.life = 0.
            self.recorded = False
            self.slot = self.bag = -1000000
        d["recent"] = (d["recent"] + entries)[-8:]
        self.advance()
        return dict(growth=bonus, penalty=penalty, level=d["level"], level_steps=d["age"],
                    regions=len(self.regions), discoveries=len(self.seen), slot_rate=self.slots/self.count,
                    bag_rate=self.bags/self.count, command_repeat=self.repeats/self.count,
                    menu_rate=self.menu/self.count)
