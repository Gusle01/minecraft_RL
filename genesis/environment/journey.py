"""한 월드 안에서만 사용하는 상대 위치와 목표 진행 상태."""
from collections import Counter
from math import atan2, degrees, dist, radians, sin, cos
import numpy as np
from .guide import kind, short, TIERS

PLAN = ("원목", "판자", "제작대", "나무 곡괭이", "조약돌", "돌 곡괭이",
        "화로", "철 원석", "철 주괴", "철 곡괭이", "다이아몬드")
COUNTS = (1,4,1,1,3,1,1,3,3,1,1)


def amounts(data):
    c = Counter()
    for item in data.get("inventory",{}).values():
        c[short(item)] += item["count"]
    return [sum(v for n,v in c.items() if kind(n)=="원목"),
            sum(v for n,v in c.items() if n.endswith("_planks")),
            c["crafting_table"], c["wooden_pickaxe"], c["cobblestone"]+c["cobbled_deepslate"],
            c["stone_pickaxe"], c["furnace"], c["raw_iron"], c["iron_ingot"],
            c["iron_pickaxe"], c["diamond"]]


class Journey:
    def __init__(self):
        self.pos = np.zeros(3)
        self.places = {}
        self.totals = Counter()
        self.deaths = Counter()
        self.history = []
        self.new_life()

    def new_life(self):
        self.peak = [0]*len(PLAN)
        self.limit = 0
        self.steps = self.wait = self.shelter = 0
        self.unsafe = False
        self.surplus = False
        self.totals.pop("escape_pending",None)
        self.mining = ""
        self.progress = 0.
        self.outcome = 0
        self.food = 1.
        self.reopen = 0
        self.menu = ""
        self.focus = ""
        self.last_block = ""
        self.attempt = ""
        self.focus_steps = 0
        self.expected = ""

    def remember(self,name,offset=(0,0,0)):
        point = self.pos + offset
        points = self.places.setdefault(name,[])
        points[:] = [p for p in points if dist(p,point)>2][-7:] + [point]

    def nearest(self,name):
        return min(self.places.get(name,[]),key=lambda p:dist(p,self.pos),default=None)

    def update(self,data,body,night,events,dead,action):
        v = data["scene"]
        self.pos += v.get("motion",[0]*3)
        block = data.get("target",{}).get("id","")
        if "relative" in v:
            key = kind(block)
            if key in ("원목","돌","석탄","철광석","다이아몬드","crafting_table","furnace","chest") or key.endswith("_bed"):
                self.remember("침대" if key.endswith("_bed") else key,v["relative"])
        if any(m.startswith("animal/") for m in v["mobs"]):
            self.remember("식량 탐색")
        danger = v["drop"] or v["burning"] or v["ahead"] in ("lava","fire") or any(m.startswith("hostile/") for m in v["mobs"])
        if danger:
            self.remember("위험")
        self.progress = 0.
        self.outcome = 0
        now = amounts(data)
        if action is None:
            self.peak = list(map(max,self.peak,now))
            self.unsafe = danger
            return
        self.steps += 1
        self.reopen = max(0,self.reopen-1)
        if self.menu and not v.get("menu"):
            self.reopen = 24
        self.menu = v.get("menu","")
        if self.attempt and action[3]==1 and not action[9]:
            self.mining = self.attempt
        self.attempt = ""
        self.wait = max(0,self.wait-1)
        if dead:
            self.remember("사망")
            self.totals["failure"] += 1
            reason = ("화염" if v["burning"] else "익사 가능성" if v["water"] and body.air<=.05
                      else "주변 적대적 몹" if any(m.startswith("hostile/") for m in v["mobs"]) else "미확인")
            self.deaths[reason] += 1
            self.outcome = -1
            return
        gain = 0.
        for i,n in enumerate(now):
            old = self.peak[i]
            if n>old:
                self.peak[i] = n
                if old<COUNTS[i]:
                    gain += .08*(min(n,COUNTS[i])-old)
                    if n>=COUNTS[i]:
                        gain += .4
                        self.history = (self.history+[(PLAN[i],self.steps)])[-12:]
                        self.totals["milestones"] += 1
        if self.unsafe and not danger and not v["water"] and not self.totals.get("escape_pending"):
            gain += .05
            self.totals["escape_pending"] = 1
        self.unsafe = danger
        if "eat" in events and body.food>self.food:
            gain += .1
        penalty = 0.
        if self.focus_steps>12 and self.focus_steps%6==0 and self.focus in ("아이템 회수","제작대","보관"):
            penalty += .01
        if action[7]==2:
            penalty += .04
        if "mine" in events:
            self.totals["mined"] += 1
            if self.wait:
                self.totals["unconfirmed"] += 1
            self.wait = 18
            self.mining = self.mining or self.last_block
            self.expected = {"stone":"cobblestone","deepslate":"cobbled_deepslate","coal_ore":"coal","iron_ore":"raw_iron","diamond_ore":"diamond"}.get(self.mining,self.mining)
            self.mining = ""
        elif self.mining and not v["mining"] and block!=self.mining:
            self.totals["interrupted"] += 1
            self.mining = ""
            self.outcome = -1
        current = sum(a["count"] for a in data["inventory"].values() if short(a)==self.expected)
        if self.wait and current>0 and any(e=="get minecraft:"+self.expected for e in events):
            self.totals["pickup"] += 1
            self.wait = 0
            self.outcome = 1
        if 39<=action[9]<1063:
            self.totals["requests"] += 1
            if any(e.startswith("craft ") for e in events):
                self.totals["crafted"] += 1
                if self.surplus:
                    penalty += .025
            elif data.get("result")=="rejected":
                self.outcome = -1
                penalty += .02
        if action[9]==1063:
            self.totals["transfers"] += 1
        if self.wait==1:
            self.wait = 0
            self.totals["unconfirmed"] += 1
        if gain:
            self.outcome = 1
        if self.outcome:
            self.totals["success" if self.outcome>0 else "failure"] += 1
        self.progress = min(gain,max(0.,8.-self.limit))-penalty
        self.limit += max(0.,self.progress)

    def advise(self, guide, rows, data, body, night, gui):
        v = data["scene"]
        target = data.get("target",{})
        block = target.get("id","")
        self.food = body.food
        self.last_block = block
        inv = {int(k):item for k,item in data["inventory"].items()}
        held = data["held"]
        transfer = v["transfer"]
        if transfer:
            rows[1063,:2] = 1
        goal,hint = guide["goal"],guide["hint"]
        urgent = goal in ("위험 회피","산소 확보","허기 회복","밤 넘기기","다른 경로 탐색")
        z = rows[1:3,32:51].copy().reshape(-1)
        z[22] = -.85
        def focus(name,reason,op=0,click=0):
            nonlocal goal,hint
            goal,hint = name,reason
            z[:35] = 0
            z[[0,3,6,11,14,17,20]] = .85
            z[8+click] = .95
            z[22] = -.85
            rows[:,51] = np.minimum(rows[:,51],0)
            if op and rows[op,0]:
                rows[op,51] = 1
        def approach(name,reason,angle):
            focus(name,reason)
            z[11:14] = 0
            z[11 if abs(angle)<7 else 12 if angle<0 else 13] = .8
            if abs(angle)<48:
                z[0],z[1] = 0,.75
                if v["wall"] and v["headroom"]:
                    z[6],z[7] = 0,.7
            if abs(v["pitch"])>25:
                z[14],z[15 if v["pitch"]>0 else 16] = 0,.65
        def use(i,operation):
            return operation if i==held else i+3
        def find(names):
            return next((i for i,a in inv.items() if short(a) in names),None)
        def navigate(key):
            p = self.nearest(key)
            if p is None:
                return False
            x,y,d = p-self.pos
            if abs(y)>6 or dist(p,self.pos)>72:
                return False
            if dist(p,self.pos)<1.8:
                self.places[key] = [q for q in self.places[key] if q is not p]
                return False
            approach(key,"기억한 위치로 이동",(degrees(atan2(-x,d))-v["heading"]+180)%360-180)
            return True
        drops = [d for d in v["drops"] if self.wait or d["id"].endswith(("_log","cobblestone","raw_iron","diamond","_pickaxe"))]
        seed = find({"wheat_seeds","carrot","potato","beetroot_seeds"})
        hoe = next((i for i,a in inv.items() if a["tool"]=="hoe"),None)
        bed = next((i for i,a in inv.items() if short(a).endswith("_bed")),None)
        furnace = find({"furnace"})
        iron = find({"raw_iron"})
        tool = max((TIERS.get(short(a),0) for a in inv.values()),default=0)
        destination = ("나무 곡괭이" if not tool else "돌 곡괭이" if tool==1 else
                       "철 곡괭이" if tool==2 else "다이아몬드")
        chest = find({"chest"})
        ready = {short(data["catalog"][i]["out"]):39+i for i in data.get("ready",[])}
        tool_recipe = ("wooden_pickaxe","stone_pickaxe","iron_pickaxe","diamond_pickaxe")[min(3,tool)]
        if self.focus in ("아이템 회수","보관","농사","아이템 관리") and self.focus_steps>=15 and not urgent:
            if gui:
                focus("재계획","창 닫기")
                z[20],z[21] = 0,1
            else:
                approach("재계획","다른 방향 탐색",65)
        elif gui and not urgent and tool_recipe in ready and tool<4:
            focus(destination,"목표 도구 제작",ready[tool_recipe])
        elif gui and not urgent and seed is not None and hoe is None and "wooden_hoe" in ready and body.food<.8:
            focus("농사","괭이 제작",ready["wooden_hoe"])
        elif not urgent and len(inv)>=32 and chest is None and "chest" in ready:
            focus("보관","상자 제작",ready["chest"])
        elif transfer and not urgent:
            focus("아이템 관리",transfer,1063)
        elif gui and v.get("menu")=="furnace" and v["burningFuel"] and not urgent and v["cooking"]>0:
            focus("철 제련","제련 결과 대기")
            z[34] = .9
        elif not gui and not urgent:
            if (v["mining"]>0 and self.mining==block and block) or hint=="조준 유지 및 채굴":
                self.attempt = block
                focus(goal,"채굴 완료까지 유지",click=1)
                z[34] = 1
                rows[0,30] = min(v["mining"],1)
            elif drops:
                d = min(drops,key=lambda a:(not a["id"].endswith(":"+self.expected),a["distance"]))
                approach("아이템 회수",d["id"],d["turn"])
            elif chest is not None and len(inv)>=32 and target and block!="chest" and v["pitch"]>30:
                focus("보관","상자 설치",use(chest,1))
            elif block=="furnace" and not self.reopen and (iron is not None or self.peak[7]):
                focus("철 제련","화로 열기",click=2)
            elif block=="chest" and not self.reopen and (len(inv)>=32 or body.food<.8):
                focus("보관","상자 열기",click=2)
            elif v.get("ripe"):
                focus("농사","성숙한 작물 수확",click=1)
            elif block=="farmland" and seed is not None:
                focus("농사","작물 심기",use(seed,1))
            elif block in ("grass_block","dirt") and hoe is not None and seed is not None:
                focus("농사","경작",use(hoe,2))
            elif night and bed is not None and target and v["pitch"]>35:
                focus("야영","침대 설치",use(bed,1))
            elif night and v["light"]<5 and self.shelter<4 and block and 10<v["pitch"]<55 and find({"dirt","cobblestone"}) is not None:
                focus("야영","가림벽 설치",use(find({"dirt","cobblestone"}),1))
                self.shelter += 1
            elif hint in ("탐색","어두운 곳에서 이동","주변 제작대 다시 찾기"):
                # 단기 생존 목표가 끝나면 보유 도구에 맞춰 중단했던 과제를 계속한다.
                key = "침대" if night and self.nearest("침대") is not None else goal
                if iron is not None and furnace is None and self.nearest("furnace") is not None:
                    key = "furnace"
                elif self.steps<90 and self.nearest("사망") is not None:
                    key = "사망"
                elif self.nearest("crafting_table") is not None and self.peak[4]>=3 and not self.peak[5]:
                    key = "crafting_table"
                if not navigate(key) and find({"crafting_table"}) is not None and tool==1 and self.peak[4]>=3:
                    table = find({"crafting_table"})
                    focus("제작대","돌 곡괭이 제작대 설치",use(table,1) if v["pitch"]>40 else 0)
                    if v["pitch"]<=40:
                        z[14],z[16] = 0,.8
                risk = self.nearest("위험")
                if risk is not None and 1.5<dist(risk,self.pos)<5:
                    a = radians(v["heading"])
                    if dist(self.pos+[-sin(a),0,cos(a)],risk)<dist(self.pos,risk):
                        z[1],z[13] = -.85,.85
        if not gui and not self.reopen and block=="crafting_table" and self.peak[4]>=3 and not self.peak[5] and not urgent:
            focus("제작대","돌 도구 제작 준비",click=2)
        if not gui and not urgent and hint=="채굴 완료까지 유지":
            for i,item in inv.items():
                if item["tool"]=="pickaxe" and held in inv and TIERS.get(short(item),0)>=TIERS.get(short(inv[held]),0) and item["remaining"]>1 and inv.get(held,{}).get("remaining")==1:
                    focus(goal,"마모된 도구 교체",use(i,0))
                    break
        # 채굴과 제련 대기는 길게, 탐색과 조준은 짧은 단위로 재판단한다.
        if not gui and hint not in ("채굴 완료까지 유지","성숙한 작물 수확"):
            z[32:35] = (.2,.55,-.6)
        if not gui and hint in ("탐색","어두운 곳에서 이동","기억한 위치로 이동","시점 전환 후 이동"):
            z[9] = -.8
            if v["wall"] and v["headroom"]:
                z[6],z[7] = 0,.9
        if not gui and hint=="채굴 완료까지 유지":
            rows[1:,51] = np.minimum(rows[1:,51],-.75)
        rows[1:3,32:51] = z.reshape(2,19)
        done = [n>=need for n,need in zip(self.peak,COUNTS)]
        index = next((i for i,b in enumerate(done) if not b),len(PLAN)-1)
        if goal!=self.focus:
            self.focus = goal
            self.focus_steps = 0
        self.focus_steps += 1
        guide.update(goal=goal,hint=hint,age=self.focus_steps,journey=dict(destination=destination,plan=PLAN,done=done,stage=PLAN[index],
            count=self.peak[index],need=COUNTS[index],memory={k:len(v) for k,v in self.places.items() if v},
            mining=v["mining"],waiting=self.wait,transfer=transfer,cooking=v.get("cooking",0),
            totals=dict(self.totals),deaths=dict(self.deaths),history=list(self.history),reward=self.progress))
