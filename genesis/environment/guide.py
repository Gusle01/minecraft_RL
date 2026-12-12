"""관측 가능한 단서와 짧은 행동 이력으로 정책의 선택 확률을 조정한다."""
from collections import Counter, deque
import numpy as np

WOOD = ("_log", "_stem")
ROCK = ("stone", "deepslate")
TIERS = {"wooden_pickaxe":1, "stone_pickaxe":2, "iron_pickaxe":3,
         "diamond_pickaxe":4, "netherite_pickaxe":5}
FOOD = {"cow", "pig", "sheep", "chicken", "rabbit"}
DANGER = {"lava", "fire", "soul_fire", "magma_block"}


def kind(name):
    if name.endswith(WOOD):
        return "원목"
    if name in ROCK:
        return "돌"
    for ore in ("coal", "iron", "diamond"):
        if name.endswith(ore+"_ore"):
            return {"coal":"석탄", "iron":"철광석", "diamond":"다이아몬드"}[ore]
    return name


def short(item):
    return item["id"].split(":")[-1]


class Guide:
    def __init__(self):
        self.history = deque(maxlen=10)
        self.goal = ""
        self.age = self.stale = self.breakout = self.resets = 0
        self.best = float("inf")
        self.summary = {}
        self.last_table = 0

    def plan(self, rows, data, body, night, gui, action=None):
        view = data.get("scene")
        if not view:
            return
        if action is not None:
            self.history.append(tuple(map(int,action)))
        recent = list(self.history)
        inv = {int(i):v for i,v in data["inventory"].items()}
        counts = Counter()
        for item in inv.values():
            counts[short(item)] += item["count"]
        hand = data["held"]
        target = data.get("target",{})
        block = target.get("id","")
        mobs = view["mobs"]
        threat = any(m.startswith("hostile/") for m in mobs)
        prey = any(m.split("/")[-1] in FOOD for m in mobs)
        danger = view["drop"] or any(view[k] in DANGER for k in ("ahead","floor"))
        wet = view["water"]
        hungry = body.food < .8
        ready = {short(data["catalog"][i]["out"]):39+i for i in data["ready"]}
        tier = max((TIERS.get(n,0) for n in counts),default=0)
        planks = sum(v for n,v in counts.items() if n.endswith("_planks"))
        stone = counts["cobblestone"]+counts["cobbled_deepslate"]
        if block=="crafting_table" or data["grid"]==3:
            self.last_table = 16
        else:
            self.last_table = max(0,self.last_table-1)
        table = self.last_table or counts["crafting_table"]
        edible = next((i for i,v in inv.items() if v["food"]>0),None)
        # 재료가 실제로 준비되면 앞 단계를 건너뛸 수 있다.
        wants = []
        if not table and (not tier or stone>=3 or counts["iron_ingot"]>=3):
            wants.append("crafting_table")
        if counts["stick"] < 2 and tier < 3:
            wants.append("stick")
        if tier < 3:
            wants += ["iron_pickaxe","stone_pickaxe","wooden_pickaxe"][0:3-tier]
        if night and not counts["torch"]:
            wants.append("torch")
        if tier and not counts["furnace"]:
            wants.append("furnace")
        if planks < 5 and tier < 3:
            wants.extend(n for n in ready if n.endswith("_planks"))
        # 현재 목표와 무관한 제작도 탐색 가능하게 둔다.
        for i in data["ready"]:
            output = short(data["catalog"][i]["out"])
            if output not in wants:
                rows[39+i,51] = -.35
        craft = next((n for n in wants if n in ready),None)
        goal = "원목"
        if tier >= 3:
            goal = "다이아몬드"
        elif tier >= 2 and (stone>=8 or counts["furnace"]):
            goal = "철광석" if counts["raw_iron"]<3 else "석탄"
        elif tier:
            goal = "돌"
        if tier<3 and counts["stick"]<2 and planks<2:
            goal = "원목"
        if not table and tier and stone>=3 and planks<4:
            goal = "원목"
        fuel = any(v["fuel"]>0 and short(v) not in ("crafting_table","stick") for v in inv.values())
        smelt = tier==2 and counts["raw_iron"]>=3 and counts["furnace"] and fuel and counts["iron_ingot"]<3
        if smelt:
            goal = "철 제련 준비"
        if not smelt and tier and not counts["coal"] and any(kind(s["id"])=="석탄" for s in view["sights"]):
            goal = "석탄"
        if hungry and prey and edible is None:
            goal = "식량 탐색"
        use_table = table and ((not tier and planks>=3) or (tier==1 and stone>=3)
                    or (tier==2 and counts["iron_ingot"]>=3) or (stone>=8 and not counts["furnace"]))
        op = 0
        hint = "탐색"
        distance = float("inf")
        # 조작 헤드별 로짓 보정값. 활성화 여부는 기존 단계 마스크가 결정한다.
        bias = [np.zeros(n) for n in (3,3,2,3,3,3,3,12,3)]
        move,side,jump,click,yaw,pitch,pose,cmd,duration = bias
        def equip(i, use):
            return use if hand==i else 3+i
        cmd[0] += 1
        jump[1] -= 1.6
        if not target and not view["entity"]:
            click[1] -= 3
        if sum(a[7]==1 for a in recent)>=2 and not gui:
            cmd[1] -= 4
        if sum(a[2] for a in recent)>=4 and not wet:
            jump[1] -= 2
        if len(recent)>=6 and all(a[4] and not (a[0] or a[1]) for a in recent[-6:]):
            yaw[0] += 3
            move[1] += 2
        if len(recent)>=6 and all(a[0] and a[0]!=b[0] for a,b in zip(recent[-6:],recent[-5:])):
            move[0] += 3
            side[1] += 2
        urgent = wet or danger or threat or view["burning"] or (hungry and edible is not None)
        if gui and (urgent or self.breakout or not craft):
            goal,hint = "주변 확인","창 닫기"
            cmd[1] += 6
            cmd[0] = 0
        elif wet:
            goal,hint = "산소 확보","수면으로 상승"
            jump[1],pitch[1],move[1] = 5,3,2
        elif danger or threat or view["burning"]:
            goal,hint = "위험 회피","후퇴 및 방향 전환"
            move[1],move[0],yaw[2] = -5,3,3
            if threat and not danger:
                move[2] += 4
        elif hungry and edible is not None:
            goal,hint,op = "허기 회복","음식 선택 및 섭취",equip(edible,2)
        elif night and block.endswith("_bed"):
            goal,hint = "밤 넘기기","침대 사용"
            click[2] = 5
        elif self.breakout:
            goal,hint = "다른 경로 탐색","시점 전환 후 이동"
            yaw[2 if self.resets%2 else 1] += 4
            move[1] += 2
            self.breakout -= 1
        elif craft:
            goal,hint,op = craft+" 제작","제작법 선택",ready[craft]
        elif smelt:
            hint = "화로에 철 원석과 연료 필요"
            i = next(i for i,v in inv.items() if short(v)=="furnace")
            op = equip(i,1)
            if view["pitch"]<40:
                pitch[2] = 4
                if op==1:
                    op = 0
        elif use_table and data["grid"]==2:
            goal = "제작대"
            if block=="crafting_table":
                hint,click[2] = "제작대 열기",5
                move[0],side[0],yaw[0],pitch[0],pose[0] = 4,4,5,5,4
            elif counts["crafting_table"]:
                i = next(i for i,v in inv.items() if short(v)=="crafting_table")
                hint,op = "바닥을 보고 설치",equip(i,1)
                pitch[2 if view["pitch"]<50 else 0] = 4
                move[0] = 3
                if op==1 and view["pitch"]<40:
                    op=0
            elif self.last_table:
                hint = "주변 제작대 다시 찾기"
                pitch[2 if view["pitch"]<30 else 0] = 3
                yaw[2] = 2
                move[0] = 3
        elif night and view["light"]<5 and counts["torch"] and target:
            goal,hint = "조명 확보","횃불 설치"
            op = equip(next(i for i,v in inv.items() if short(v)=="torch"),1)
        else:
            candidates = [s for s in view["sights"] if kind(s["id"])==goal]
            if kind(block)==goal:
                distance = 0
                need = {"돌":1,"석탄":1,"철광석":2,"다이아몬드":3}.get(goal,0)
                if need and not target["suitable"]:
                    i = next((i for i,v in inv.items() if TIERS.get(short(v),0)>=need),None)
                    if i is not None:
                        hint,op = "곡괭이 선택",equip(i,0)
                else:
                    hint = "조준 유지 및 채굴"
                    for z in (move,side,yaw,pitch):
                        z[0] = 5
                    jump[1],click[1],duration[2] = -5,5,4
            elif candidates:
                s = min(candidates,key=lambda t:t["distance"]+abs(t["yaw"])/12)
                distance = s["distance"]
                hint = "조준 및 접근"
                for z,d in ((yaw,s["yaw"]),(pitch,s["pitch"]-view["pitch"])):
                    z[0 if abs(d)<6 else 1 if d<0 else 2] = 4
                move[1],side[0] = 3,3
            else:
                move[1] += 2
                pitch[0 if abs(view["pitch"])<15 else 1 if view["pitch"]>0 else 2] = 3
                if night and view["light"]<5:
                    hint = "어두운 곳에서 이동"
                    pose[1] += 1
            if view["wall"] and distance!=0:
                if view["headroom"]:
                    jump[1] = 3
                else:
                    move[1],yaw[2] = -2,3
        if goal!=self.goal:
            self.age = self.stale = 0
            self.best = float("inf")
        self.goal = goal
        self.age += 1
        self.stale += 1
        if distance < self.best-.25:
            self.best,self.stale = distance,0
        if not urgent and (self.stale>=32 or self.age>=96):
            self.resets += 1
            self.breakout = 6
            self.age = self.stale = 0
        if goal == "식량 탐색":
            hint = "보이는 식량원에 접근"
            yaw[0] += 2
            move[1] += 1
        if op and rows[op,0]:
            rows[op,51] = 1
        # E 입력의 예약 공간을 사용해 기존 가중치와 Adam 상태를 유지한다.
        facts = [night,threat,prey,wet,danger,view["wall"],view["headroom"],view["burning"],
                 view["light"]/15,tier/5,hungry,self.stale/32,self.age/96,body.air,
                 *(goal==k for k in ("원목","돌","석탄","철광석","다이아몬드"))]
        rows[0,32:51] = np.clip(facts,0,1)
        rows[1:3,32:51] = np.clip(np.pad(np.concatenate(bias),(0,3))/6,-1,1).reshape(2,19)
        rows[2,48:51] = (bool(smelt),bool(fuel),1)
        self.summary = dict(goal=goal,hint=hint,age=self.age,stale=self.stale,resets=self.resets,
                            block=block,mobs=mobs,night=night,light=view["light"],danger=danger,
                            ahead=view["ahead"],wall=view["wall"],water=wet)
