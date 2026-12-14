from BaseClasses import Item, ItemClassification

from .data import GAME_NAME, ITEM_TABLE

CLASSIFICATION = {
    "progression": ItemClassification.progression,
    "useful": ItemClassification.useful,
    "filler": ItemClassification.filler,
    "trap": ItemClassification.trap,
}

item_name_to_id = {name: data["id"] for name, data in ITEM_TABLE.items() if data["id"] is not None}

item_name_groups = {}
for _name, _data in ITEM_TABLE.items():
    if _data["group"]:
        item_name_groups.setdefault(_data["group"], set()).add(_name)

FILLER_ITEMS = ["Coins (10)", "Coins (30)"]
TRAP_ITEMS = ["Chaser Trap", "Hangover Trap", "Trick Tax Trap"]


class DrunkenGoddessRefluxItem(Item):
    game: str = GAME_NAME
