"""Rule helpers.

A rule in world_data.json is null (always reachable) or an object with any of:
  items:  list of item names that must all be held
  tricks: minimum number of distinct trick cards held
  drinks: minimum number of distinct drinks unlocked
"""
from typing import Any, Callable, Dict, List, Optional

from BaseClasses import CollectionState


def make_rule(rule: Optional[Dict[str, Any]], player: int,
              trick_names: List[str], drink_names: List[str]) -> Callable[[CollectionState], bool]:
    if not rule:
        return lambda state: True
    items = tuple(rule.get("items", ()))
    tricks = int(rule.get("tricks", 0))
    drinks = int(rule.get("drinks", 0))

    def check(state: CollectionState) -> bool:
        if items and not state.has_all(items, player):
            return False
        if tricks and not state.has_from_list_unique(trick_names, player, tricks):
            return False
        if drinks and not state.has_from_list_unique(drink_names, player, drinks):
            return False
        return True

    return check
