import math


def initial():
    return dict(steps=0, seconds=0., deaths=0, lives=[], distance=0., updates=0)


class Tracker:
    def __init__(self, stats):
        self.stats = stats
        self.cells = set()
        self.life = 0.
        self.last = None
        self.repeats = 0
        self.idle = 0.
        self.stationary = 0.
        self.count = 0
        self.jumps = self.turns = self.still = self.clicks = 0

    def observe(self, before, after, action):
        stats = self.stats
        dt = max(0, after.tick - before.tick) / 20
        self.life += dt
        self.count += 1
        self.jumps += int(action[2] != 0)
        self.turns += int(action[4] != 0 and not any(action[:3]))
        self.still += int(not any(action))
        self.clicks += int(action[3] != 0)
        d = math.dist(before.position, after.position)
        stats["distance"] += d
        x, _, z = after.position
        self.cells.add((math.floor(x), math.floor(z)))
        self.repeats += int(action == self.last)
        self.last = action
        self.idle = self.idle + dt if d < 0.02 else 0.
        self.stationary = max(self.stationary, self.idle)
        if after.reward.dead:
            stats["deaths"] += 1
            stats["lives"].append(self.life)
            self.life = self.idle = 0.
            self.last = None
        lives = stats["lives"]
        return dict(life=self.life, best=max(lives, default=0), average=sum(lives)/max(1, len(lives)),
                    area=len(self.cells), repeat=self.repeats/self.count, idle=self.idle,
                    longest_idle=self.stationary, deaths=stats["deaths"], distance=stats["distance"],
                    jump_rate=self.jumps/self.count, turn_rate=self.turns/self.count,
                    noop_rate=self.still/self.count, click_rate=self.clicks/self.count,
                    exploration_rate=len(self.cells)/self.count)
