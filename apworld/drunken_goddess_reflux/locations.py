from BaseClasses import Location

from .data import GAME_NAME, LOCATION_TABLE

# Event locations (goal bookkeeping) have no id and are never sent by the client.
location_name_to_id = {name: data["id"] for name, data in LOCATION_TABLE.items() if data["kind"] != "event"}

location_name_groups = {}
for _name, _data in LOCATION_TABLE.items():
    if _data["kind"] != "event" and _data["group"]:
        location_name_groups.setdefault(_data["group"], set()).add(_name)


class DrunkenGoddessRefluxLocation(Location):
    game: str = GAME_NAME
