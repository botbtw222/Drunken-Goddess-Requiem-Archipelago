"""
Single source of truth for the Drunken Goddess Reflux Archipelago world.

Run:  python tools/build_world_data.py
Writes apworld/drunken_goddess_reflux/data/world_data.json (read by the apworld and the
bridge client) and mod/DrunkenGoddessRefluxAP/Scripts/ids.lua (read by the UE4SS mod).

Every id / name here that is marked GUESS was inferred from asset names in the game's
.utoc and from reflected names in the Shipping exe, not from running the game. Press F7
in-game with the mod loaded to dump the real tables and correct them here.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = "Drunken Goddess Reflux"
VERSION = "0.1.0"
BASE_ID = 4150720000  # Steam app id 4150720 * 1000


# --------------------------------------------------------------------------- items
# Player trick cards (DA_SkillItemV2_0001..0010). Names come from the CS_Trick_* cutscene
# assets; the mapping of name -> SkillItemID is a GUESS (alphabetical order).
# DA_SkillItemV2_0001..0010, ids and ItemName read from the game at runtime.
TRICKS = [
    (1, "Check"), (2, "Double-Fist"), (3, "Cool Off"), (4, "Demon's Blessing"), (5, "Bell of Confusion"),
    (6, "Breakthrough"), (7, "Doping"), (8, "Heaven or Hell"), (9, "Pukey Kiss"), (10, "Resetting Shot"),
]
# DA_SkillItemV2_0101..0104 / 0201..0204: ranked passive cards (runtime names).
TRICK_RANKUPS = [(101, "Demon's Liver Lv. 1"), (102, "Demon's Liver Lv. 2"), (103, "Demon's Liver Lv. 3"), (104, "Demon's Liver Lv. MAX"),
                 (201, "Bad Buzz Lv. 1"), (202, "Bad Buzz Lv. 2"), (203, "Bad Buzz Lv. 3"), (204, "Bad Buzz Lv. MAX")]

# DA_Drink_0010..0120, ids and names read from the game's BCS_DrinkDataAsset objects at runtime.
DRINKS = [
    (10, "Hellmouth"), (20, "Hellquila"), (30, "Water"), (40, "Hellspirytus"), (50, "Lucifabsinthe"),
    (60, "Belphemead"), (70, "Asmoretto"), (80, "Satavodka"), (90, "Mammotreau"), (100, "Leviavit"),
    (110, "Beelzebourbon"), (120, "Astaquila"),
]
WATER_ID = next(i for i, n in DRINKS if n == "Water")
SHUFFLED_DRINKS = [d for d in DRINKS if d[1] != "Water"]  # Water is never gated

# KeyItemID values from BCS_KeyItemDataAsset (runtime dump).
KEY_ITEMS = [("KEY_SILVER", "Silver Key"), ("KEY_GOLD", "Golden Key"), ("KEY_GODDESS_FRAGMENT", "Goddess Fragment")]

# SoulID values and display names from BCS_SoulDataAsset (runtime dump); "Soul" dropped from names.
SOULS_COMMON = [("SOULS_COMMON_BLESSED01", "Blessed"), ("SOULS_COMMON_DRUNKARD01", "Drunkard's"),
                ("SOULS_COMMON_ENVY05", "Envious V"), ("SOULS_COMMON_GLUTTONY05", "Gluttonous V"),
                ("SOULS_COMMON_GREED05", "Greedy V"), ("SOULS_COMMON_LUST05", "Lustful V"),
                ("SOULS_COMMON_MISER01", "Miser's"), ("SOULS_COMMON_PRIDE05", "Prideful V"),
                ("SOULS_COMMON_REJECTION01", "Intolerant"), ("SOULS_COMMON_SLOTH05", "Slothful V"),
                ("SOULS_COMMON_WRATH05", "Wrathful V")]
SOULS_SPECIAL = [("SOULS_SPECIAL_GOLD01", "Golden"), ("SOULS_SPECIAL_SILVER01", "Silver")]
_ROMAN = ["I", "II", "III", "IV"]
SOULS_UNIQUE = []
for sin, adj in (("ENVY", "Envious"), ("GLUTTONY", "Gluttonous"), ("GREED", "Greedy"), ("LUST", "Lustful"),
                 ("PRIDE", "Prideful"), ("SLOTH", "Slothful"), ("WRATH", "Wrathful")):
    for i in range(1, 5):
        SOULS_UNIQUE.append((f"SOULS_UNIQUE_{sin}0{i}", f"{adj} {_ROMAN[i-1]}"))
for sid, adj, n in (("DAREKA", "Lost", 3), ("ICE", "Cursed", 3)):
    for i in range(1, n + 1):
        SOULS_UNIQUE.append((f"SOULS_UNIQUE_{sid}0{i}", f"{adj} {_ROMAN[i-1]}"))
for sid, adj in (("CHARITY", "Benevolent"), ("COURAGE", "Courageous"), ("FAITH", "Faithful"), ("HOPE", "Hopeful"),
                 ("JUSTICE", "Just"), ("ORDER", "Disciplined"), ("PRUDENCE", "Prudent")):
    SOULS_UNIQUE.append((f"SOULS_UNIQUE_{sid}01", adj))

ENDING_COUNT = 10          # EVENT_END02..END10 cutscenes + 10 hidden ending achievements
MAX_GAME_LEVEL = 5         # DA_GameLevel_01..05
MAX_BATTLE_WIN_CHECKS = 30


def item(name, key, kind, classification, count=1, group=""):
    return {"name": name, "key": key, "kind": kind, "classification": classification, "count": count, "group": group}


def build_items():
    items = []
    for sid, name in TRICKS:
        items.append(item(f"Trick: {name}", f"trick:{sid}", "trick", "progression", group="Tricks"))
    for sid, name in TRICK_RANKUPS:
        items.append(item(f"Trick: {name}", f"trick:{sid}", "trick_rankup", "useful", group="Trick Rank-Ups"))
    for did, name in SHUFFLED_DRINKS:
        items.append(item(f"Drink: {name}", f"drink:{did}", "drink", "progression", group="Drinks"))
    for kid, name in KEY_ITEMS:
        items.append(item(name, f"key_item:{kid}", "key_item", "progression", group="Key Items"))
    items.append(item("Tolerance Up", "alcohol_max:1", "stat", "useful", count=8, group="Stats"))
    items.append(item("Extra Trick Slot", "trick_slot:1", "stat", "useful", count=2, group="Stats"))
    items.append(item("Coins (10)", "coins:10", "filler", "filler", count=0, group="Coins"))
    items.append(item("Coins (30)", "coins:30", "filler", "filler", count=0, group="Coins"))
    items.append(item("Chaser Trap", "trap:chaser", "trap", "trap", count=0, group="Traps"))
    items.append(item("Hangover Trap", "trap:hangover", "trap", "trap", count=0, group="Traps"))
    items.append(item("Trick Tax Trap", "trap:tax", "trap", "trap", count=0, group="Traps"))
    items.append(item("Victory", "event:victory", "event", "progression", count=0, group=""))
    for i, it in enumerate(items):
        it["id"] = None if it["kind"] == "event" else BASE_ID + i
    return items


# --------------------------------------------------------------------------- locations
def loc(name, key, group, region, rule=None, kind="check"):
    return {"name": name, "key": key, "group": group, "region": region, "rule": rule, "kind": kind}


def R(tricks=0, drinks=0, items=()):
    rule = {}
    if tricks:
        rule["tricks"] = tricks
    if drinks:
        rule["drinks"] = drinks
    if items:
        rule["items"] = list(items)
    return rule or None


def build_locations():
    locs = []
    # Battles ------------------------------------------------------------------
    for lvl in range(1, MAX_GAME_LEVEL + 1):
        locs.append(loc(f"Battle Win: Level {lvl}", f"battle_win_level:{lvl}", "Battles", f"Level {lvl}"))
    for n in range(1, MAX_BATTLE_WIN_CHECKS + 1):
        # cumulative wins: more wins realistically need more tricks / drinks
        locs.append(loc(f"Battle Wins: {n}", f"battle_wins:{n}", "Battle Count", "Bar",
                        R(tricks=min((n + 2) // 3, 8), drinks=min(n // 4, 6))))
    # Endings ------------------------------------------------------------------
    # Which ending needs which key is a GUESS; see README "What is guessed".
    ending_rules = {
        1: None,
        2: R(tricks=3), 3: R(tricks=3), 4: R(tricks=3), 5: R(tricks=3), 6: R(tricks=4),
        7: R(tricks=4, items=["Silver Key"]),
        8: R(tricks=4, items=["Golden Key"]),
        9: R(tricks=5, drinks=4, items=["Silver Key", "Golden Key", "Goddess Fragment"]),
        10: R(tricks=6, drinks=6, items=["Silver Key", "Golden Key", "Goddess Fragment"]),
    }
    for e in range(1, ENDING_COUNT + 1):
        locs.append(loc(f"Ending #{e}", f"ending:{e}", "Endings", "Endings", ending_rules[e]))
    # Key items (found while exploring Pandemonium between battles) -------------
    locs.append(loc("Find Silver Key", "key_item:KEY_SILVER", "Key Items", "Bar", R(tricks=2)))
    locs.append(loc("Find Golden Key", "key_item:KEY_GOLD", "Key Items", "Bar", R(tricks=3)))
    locs.append(loc("Find Goddess Fragment", "key_item:KEY_GODDESS_FRAGMENT", "Key Items", "Bar",
                    R(tricks=4, items=["Silver Key", "Golden Key"])))
    # Tricks: first use of each card needs the card
    for sid, name in TRICKS:
        locs.append(loc(f"First Use: {name}", f"trick_used:{sid}", "Trick Uses", "Level 1", R(items=[f"Trick: {name}"])))
    # Drinks: vanilla unlock moments (reward effects / interact objects) become checks
    for did, name in SHUFFLED_DRINKS:
        tier = 0 if did <= 60 else (2 if did <= 100 else 4)
        locs.append(loc(f"Unlock Drink: {name}", f"drink_unlocked:{did}", "Drink Unlocks", "Bar", R(tricks=tier)))
    # Souls
    for sid, name in SOULS_COMMON:
        locs.append(loc(f"Soul: {name}", f"soul:{sid}", "Common Souls", "Bar"))
    locs.append(loc("Soul: Golden", "soul:SOULS_SPECIAL_GOLD01", "Special Souls", "Bar", R(tricks=3, items=["Golden Key"])))
    locs.append(loc("Soul: Silver", "soul:SOULS_SPECIAL_SILVER01", "Special Souls", "Bar", R(tricks=2, items=["Silver Key"])))
    for sid, name in SOULS_UNIQUE:
        locs.append(loc(f"Soul: {name}", f"soul:{sid}", "Unique Souls", "Bar", R(tricks=2)))
    # Secrets
    locs.append(loc("Rabbit Memo", "rabbit:1", "Secrets", "Bar"))
    locs.append(loc("Hold 50 Coins", "coins:50", "Secrets", "Bar", R(tricks=2)))
    locs.append(loc("Hold 99 Coins", "coins:99", "Secrets", "Bar", R(tricks=3)))
    # Goal event
    locs.append(loc("Goal", "event:goal", "", "Endings", None, kind="event"))
    for i, l in enumerate(locs):
        l["id"] = None if l["kind"] == "event" else BASE_ID + i
    return locs


REGIONS = ["Menu", "Bar", "Level 1", "Level 2", "Level 3", "Level 4", "Level 5", "Endings"]
EXITS = [
    {"from": "Menu", "to": "Bar", "rule": None},
    {"from": "Bar", "to": "Level 1", "rule": None},
    {"from": "Level 1", "to": "Level 2", "rule": R(tricks=1)},
    {"from": "Level 2", "to": "Level 3", "rule": R(tricks=2, drinks=1)},
    {"from": "Level 3", "to": "Level 4", "rule": R(tricks=3, drinks=2)},
    {"from": "Level 4", "to": "Level 5", "rule": R(tricks=4, drinks=3)},
    {"from": "Bar", "to": "Endings", "rule": None},
]


def main():
    items = build_items()
    locations = build_locations()
    assert len({i["name"] for i in items}) == len(items), "duplicate item name"
    assert len({l["name"] for l in locations}) == len(locations), "duplicate location name"
    assert len({l["key"] for l in locations}) == len(locations), "duplicate location key"
    data = {
        "game": GAME, "version": VERSION, "base_id": BASE_ID,
        "max_game_level": MAX_GAME_LEVEL, "ending_count": ENDING_COUNT,
        "max_battle_win_checks": MAX_BATTLE_WIN_CHECKS,
        "regions": REGIONS, "exits": EXITS, "items": items, "locations": locations,
    }
    out = os.path.join(ROOT, "apworld", "drunken_goddess_reflux", "data", "world_data.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    # Lua id tables for the mod (names only; the bridge does all AP mapping)
    lua = ["-- generated by tools/build_world_data.py; do not edit by hand", "local M = {}",
           "M.TRICKS = {" + ", ".join(f'[{sid}] = "{name}"' for sid, name in TRICKS + TRICK_RANKUPS) + "}",
           "M.DRINKS = {" + ", ".join(f'[{did}] = "{name}"' for did, name in DRINKS) + "}",
           "M.KEY_ITEMS = {" + ", ".join(f'["{kid}"] = "{name}"' for kid, name in KEY_ITEMS) + "}",
           f"M.MAX_GAME_LEVEL = {MAX_GAME_LEVEL}", f"M.ENDING_COUNT = {ENDING_COUNT}", f"M.WATER_ID = {WATER_ID}", "return M", ""]
    with open(os.path.join(ROOT, "mod", "DrunkenGoddessRefluxAP", "Scripts", "ids.lua"), "w", encoding="utf-8") as f:
        f.write("\n".join(lua))
    real = [l for l in locations if l["kind"] != "event"]
    print(f"wrote {out}: {len(items)} items, {len(real)} locations")


if __name__ == "__main__":
    sys.exit(main())
