"""게임에서 받은 항목과 제작법을 같은 순서의 관측 행과 조작으로 변환한다."""
import zlib

import numpy as np

FIRST_RECIPE = 39
TRANSFER = FIRST_RECIPE + 1024
OPTIONS = TRANSFER + 1
WIDTH = 52
TOOLS = ("pickaxe", "axe", "shovel", "hoe", "shears", "other")


def identity(name):
    return np.frombuffer(zlib.crc32(name.encode()).to_bytes(4, "big"), np.uint8) / 255.


def describe(row, item):
    row[2:6] = identity(item["id"])
    row[6:14] = (item["count"]/64, item["food"]/20, item["remaining"]/max(item["max"], 1),
                 item["max"]/4096, item["place"], item["fuel"] > 0, item["fuel"]/20000,
                 item["hardness"]/50)
    for i, tool in enumerate(TOOLS):
        row[14+i] = item["tool"] == tool


class Knowledge:
    def __init__(self):
        self.catalog = None
        self.template = np.zeros((OPTIONS, WIDTH), np.float32)
        self.summary = {}

    def build(self, data, gui=False, previous=0):
        recipes = data.get("catalog", [])
        if len(recipes) > TRANSFER - FIRST_RECIPE:
            raise ValueError("현재 제작법 상한 1024개 초과")
        if self.catalog is not recipes:
            self.catalog = recipes
            self.template.fill(0)
            self.ingredients = {}
            for i, recipe in enumerate(recipes):
                row = self.template[FIRST_RECIPE+i]
                row[1] = 1
                describe(row, recipe["out"])
                row[20:23] = (recipe["width"]/3, recipe["table"], 1)
                for j, choices in enumerate(recipe["ingredients"][:9]):
                    for name in set(choices):
                        self.ingredients.setdefault(name,[]).append((FIRST_RECIPE+i,42+j))
                    if choices:
                        row[24+2*j:26+2*j] = identity("|".join(choices))[:2]
        rows = self.template.copy()
        inventory = data.get("inventory", {})
        held = data.get("held", 0)
        hand = inventory.get(str(held))
        target = data.get("target", {})
        rows[0, :2] = 1
        rows[0, 20:26] = (data.get("grid", 0)/3, gui, bool(target), target.get("hardness",0)/50,
                            target.get("speed",0)/64, target.get("suitable",False))
        rows[0, 26:30] = (previous == 1, previous == 2, 3 <= previous < FIRST_RECIPE,
                           previous >= FIRST_RECIPE)
        for slot, item in inventory.items():
            i = int(slot)
            if not 0 <= i < 36:
                raise ValueError("잘못된 보유 슬롯")
            row = rows[3+i]
            describe(row, item)
            row[0:2] = (not gui and i != held, 1)
            row[20:23] = (i/35, i == held, i < 9)
        if hand:
            describe(rows[0], hand)
            rows[1:3] = rows[0]
            rows[1, 0] = not gui and hand["place"] and bool(target)
            rows[2, 0] = not gui and not hand["place"]
        elif target:
            rows[2, :2] = (not gui, 1)
        rows[1, 30] = 1
        rows[2, 31] = 1
        for i in data.get("materials", []):
            rows[FIRST_RECIPE+i, 23] = 1
        ready = data.get("ready", [])
        for i in ready:
            rows[FIRST_RECIPE+i, 0] = 1
        # 각 칸에 허용되는 대체 재료 중 실제 보유 수량을 따로 표시한다.
        quantities = {}
        for item in inventory.values():
            name = item["id"]
            quantities[name] = quantities.get(name,0) + item["count"]
        for name,count in quantities.items():
            for i,j in self.ingredients.get(name,()):
                rows[i,j] += count/9
        np.clip(rows, -1, 1, out=rows)
        self.summary = {"catalog":len(recipes), "ready":len(ready), "grid":data.get("grid",0),
                        "hand":hand, "target":target, "inventory":inventory,
                        "recipes":[dict(recipes[i], ready=i in ready) for i in data.get("materials",[])],
                        "result":data.get("result","")}
        return rows


def label(op, data):
    if op == TRANSFER:
        return data["scene"]["transfer"]
    if op < 3:
        return ("일반 조작", "설치", "사용")[op]
    if op < FIRST_RECIPE:
        return f"손에 들기 · {op-2}번"
    return "제작 · " + data["catalog"][op-FIRST_RECIPE]["out"]["id"]
