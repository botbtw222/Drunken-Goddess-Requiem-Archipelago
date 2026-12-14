"""
Drunken Goddess Reflux - an Archipelago world for the Unreal Engine 5 drinking duel.

Companion to the DrunkenGoddessRefluxAP UE4SS mod. The game has no network client, so a
bridge client (client.py, listed in the Archipelago Launcher) talks to the server and
exchanges plain text files with the mod in %LOCALAPPDATA%\\DrunkenGoddessRefluxAP.
Every item, location and rule comes from data/world_data.json.
"""
from typing import Any, Dict, List, Mapping

from BaseClasses import ItemClassification, Region, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.generic.Rules import set_rule
from worlds.LauncherComponents import Component, Type, components

from .data import (DRINK_NAMES, EXITS, GAME_NAME, ITEM_KEY, ITEM_TABLE, LOCATION_TABLE, REGIONS, TRICK_NAMES,
                   WORLD_VERSION)
from .items import CLASSIFICATION, FILLER_ITEMS, TRAP_ITEMS, DrunkenGoddessRefluxItem, item_name_groups, item_name_to_id
from .locations import DrunkenGoddessRefluxLocation, location_name_groups, location_name_to_id
from .options import DrunkenGoddessRefluxOptions, SoulChecks
from .rules import make_rule


def _launch_client(*args: str) -> None:
    from .client import launch
    try:
        from worlds.LauncherComponents import launch as launch_component
        launch_component(launch, name="DrunkenGoddessRefluxClient", args=args)
    except ImportError:  # Archipelago < 0.5.1
        from worlds.LauncherComponents import launch_subprocess
        launch_subprocess(launch, name="DrunkenGoddessRefluxClient", args=args)


components.append(Component("Drunken Goddess Reflux Client", func=_launch_client, component_type=Type.CLIENT))


class DrunkenGoddessRefluxWeb(WebWorld):
    theme = "partyTime"
    tutorials = [Tutorial(
        "Multiworld Setup Guide",
        "A guide to installing the UE4SS mod and bridge client for Drunken Goddess Reflux.",
        "English",
        "setup_en.md",
        "setup/en",
        ["cerip"],
    )]


class DrunkenGoddessRefluxWorld(World):
    """
    Drunken Goddess Reflux is a Russian-roulette drinking duel against Femme Soule, the demon
    bartender of Pandemonium. This world shuffles your trick cards, the demon drinks, the three
    key items and tolerance boosts across the multiworld; battle wins, endings, soul pickups and
    first trick uses send checks.
    """
    game = GAME_NAME
    web = DrunkenGoddessRefluxWeb()
    options_dataclass = DrunkenGoddessRefluxOptions
    options: DrunkenGoddessRefluxOptions
    topology_present = True
    origin_region_name = "Menu"

    item_name_to_id = item_name_to_id
    location_name_to_id = location_name_to_id
    item_name_groups = item_name_groups
    location_name_groups = location_name_groups

    def __init__(self, multiworld, player):
        super().__init__(multiworld, player)
        self.active_locations: List[Dict[str, Any]] = []
        self.starting_tricks: List[str] = []
        self.starting_drinks: List[str] = []

    # ------------------------------------------------------------------ helpers
    def _group_enabled(self, group: str) -> bool:
        o = self.options
        if group == "Battle Count":
            return True  # filtered per-location by count
        if group == "Endings":
            return bool(o.ending_checks)
        if group == "Trick Uses":
            return bool(o.trick_use_checks)
        if group == "Drink Unlocks":
            return bool(o.drink_unlock_checks)
        if group == "Key Items":
            return bool(o.shuffle_key_items)
        if group == "Common Souls":
            return o.soul_checks >= SoulChecks.option_common
        if group == "Special Souls":
            return o.soul_checks >= SoulChecks.option_common_and_special
        if group == "Unique Souls":
            return o.soul_checks >= SoulChecks.option_all
        if group == "Secrets":
            return bool(o.secret_checks)
        return True

    def _location_enabled(self, loc: Dict[str, Any]) -> bool:
        if loc["kind"] == "event":
            return True
        if loc["group"] == "Battle Count":
            n = int(loc["key"].split(":")[1])
            return n <= self.options.battle_win_checks.value
        return self._group_enabled(loc["group"])

    def _rule(self, rule):
        if rule and not self.options.shuffle_key_items and rule.get("items"):
            rule = dict(rule)
            rule["items"] = [i for i in rule["items"] if i not in ("Silver Key", "Golden Key", "Goddess Fragment")]
        return make_rule(rule, self.player, TRICK_NAMES, DRINK_NAMES)

    # ------------------------------------------------------------------ generation steps
    def generate_early(self) -> None:
        self.starting_tricks = self.random.sample(TRICK_NAMES, self.options.starting_tricks.value)
        self.starting_drinks = self.random.sample(DRINK_NAMES, self.options.starting_drinks.value)
        for name in self.starting_tricks + self.starting_drinks:
            self.multiworld.push_precollected(self.create_item(name))
        self.active_locations = [loc for loc in LOCATION_TABLE.values() if self._location_enabled(loc)]

    def create_regions(self) -> None:
        regions = {name: Region(name, self.player, self.multiworld) for name in REGIONS}
        self.multiworld.regions.extend(regions.values())
        for ex in EXITS:
            regions[ex["from"]].connect(regions[ex["to"]], f"{ex['from']} -> {ex['to']}", self._rule(ex["rule"]))
        for loc in self.active_locations:
            region = regions[loc["region"]]
            address = None if loc["kind"] == "event" else loc["id"]
            location = DrunkenGoddessRefluxLocation(self.player, loc["name"], address, region)
            if loc["kind"] == "event":
                set_rule(location, self._goal_rule())
                location.place_locked_item(self.create_item("Victory"))
            elif loc["rule"]:
                set_rule(location, self._rule(loc["rule"]))
            region.locations.append(location)

    def _goal_rule(self):
        # Reaching N distinct endings needs roughly the requirements of the N-th hardest ending.
        n = self.options.required_endings.value
        rule: Dict[str, Any] = {"tricks": min(2 + n, 8), "drinks": min(n, 6)}
        if n >= 7:
            rule["items"] = ["Silver Key", "Golden Key"]
        if n >= 9:
            rule["items"] = ["Silver Key", "Golden Key", "Goddess Fragment"]
        return self._rule(rule)

    def create_item(self, name: str) -> DrunkenGoddessRefluxItem:
        data = ITEM_TABLE[name]
        return DrunkenGoddessRefluxItem(name, CLASSIFICATION[data["classification"]], data["id"], self.player)

    def create_items(self) -> None:
        pool: List[DrunkenGoddessRefluxItem] = []
        for name, data in ITEM_TABLE.items():
            if data["kind"] in ("event", "filler", "trap"):
                continue
            if data["kind"] == "trick_rankup" and not self.options.trick_rank_up_items:
                continue
            if data["kind"] == "key_item" and not self.options.shuffle_key_items:
                continue
            if name in self.starting_tricks or name in self.starting_drinks:
                continue
            pool.extend(self.create_item(name) for _ in range(data["count"]))

        real_location_count = sum(1 for loc in self.active_locations if loc["kind"] != "event")
        while len(pool) > real_location_count and any(i.classification == ItemClassification.useful for i in pool):
            # too few checks for everything: drop useful (non-progression) items first
            pool.remove(next(i for i in reversed(pool) if i.classification == ItemClassification.useful))
        if len(pool) > real_location_count:
            raise RuntimeError(f"{GAME_NAME}: {len(pool)} items for {real_location_count} locations; "
                               f"enable more checks (battle_win_checks, soul_checks) or shuffle fewer items")
        while len(pool) < real_location_count:
            pool.append(self.create_item(self.get_filler_item_name()))
        self.multiworld.itempool.extend(pool)

    def get_filler_item_name(self) -> str:
        if self.options.traps and self.random.randint(1, 100) <= self.options.trap_percentage.value:
            return self.random.choice(TRAP_ITEMS)
        return self.random.choice(FILLER_ITEMS)

    def set_rules(self) -> None:
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)

    def fill_slot_data(self) -> Mapping[str, Any]:
        slot_data = self.options.as_dict(
            "required_endings", "starting_tricks", "starting_drinks", "battle_win_checks", "ending_checks",
            "trick_use_checks", "drink_unlock_checks", "shuffle_key_items", "soul_checks", "secret_checks",
            "trick_rank_up_items", "traps", "death_link",
        )
        slot_data["world_version"] = WORLD_VERSION
        slot_data["seed_name"] = self.multiworld.seed_name
        slot_data["starting_trick_keys"] = [ITEM_KEY[n] for n in self.starting_tricks]
        slot_data["starting_drink_keys"] = [ITEM_KEY[n] for n in self.starting_drinks]
        return slot_data
