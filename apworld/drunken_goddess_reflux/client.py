"""
Bridge client for Drunken Goddess Reflux.

The game runs a UE4SS Lua mod that cannot open sockets, so this client sits between the
Archipelago server and a folder of plain text files:

  %LOCALAPPDATA%\\DrunkenGoddessRefluxAP\\
    session.txt    client -> mod   current seed/slot and options (key=value lines)
    items.txt      client -> mod   every received item: index|key|name|sender
    checks.log     mod -> client   one "<session>|<key>" line per in-game event (append only)
    deathlink.txt  client -> mod   a line per incoming death link (mod truncates it)
    status.txt     mod -> client   heartbeat / debug info written by the mod

Protocol keys are defined in data/world_data.json (locations: "key", items: "key").
"""
import asyncio
import json
import os
import re
import time
from typing import Dict, List, Optional, Set

import Utils
from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, logger, server_loop
from NetUtils import ClientStatus

from .data import GAME_NAME, ITEM_KEY, LOCATION_BY_KEY, LOCATION_TABLE, WORLD_VERSION

BRIDGE_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "DrunkenGoddessRefluxAP")
POLL_SECONDS = 0.5

_SOUL_KEYS = {k[len("soul:"):].lower(): name for k, name in LOCATION_BY_KEY.items() if k.startswith("soul:")}
_KEY_ITEM_KEYS = {k[len("key_item:"):].lower(): name for k, name in LOCATION_BY_KEY.items() if k.startswith("key_item:")}
_COIN_THRESHOLDS = sorted(int(k.split(":")[1]) for k in LOCATION_BY_KEY if k.startswith("coins:"))
_BATTLE_WIN_MAX = max(int(k.split(":")[1]) for k in LOCATION_BY_KEY if k.startswith("battle_wins:"))


def _digits(raw: str) -> Optional[int]:
    m = re.search(r"(\d+)", raw)
    return int(m.group(1)) if m else None


def _atomic_write(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


class DGRCommandProcessor(ClientCommandProcessor):
    ctx: "DGRContext"

    def _cmd_resync(self) -> None:
        """Rewrite items.txt and session.txt for the mod."""
        self.ctx.write_session()
        self.ctx.write_items()
        self.output("Rewrote session.txt and items.txt")

    def _cmd_bridge(self) -> None:
        """Show the bridge folder and mod status."""
        self.output(f"Bridge folder: {BRIDGE_DIR}")
        self.output(f"Mod status: {self.ctx.read_status() or '(no status.txt yet - is the mod loaded?)'}")

    def _cmd_checks(self) -> None:
        """List unknown events the mod reported (useful when ids are guessed wrong)."""
        if not self.ctx.unknown_events:
            self.output("No unknown events.")
        for ev in sorted(self.ctx.unknown_events):
            self.output(f"  {ev}")


class DGRContext(CommonContext):
    game = GAME_NAME
    items_handling = 0b111  # remote items, own items, starting inventory
    command_processor = DGRCommandProcessor
    tags = {"AP"}

    def __init__(self, server_address: Optional[str], password: Optional[str]) -> None:
        super().__init__(server_address, password)
        self.slot_data: Dict = {}
        self.session: str = ""
        self.checks_offset: int = 0
        self.battle_wins: int = 0
        self.sent_keys: Set[str] = set()
        self.unknown_events: Set[str] = set()
        self.pending_deaths: List[str] = []
        self.last_death_sent: float = 0.0
        self.watcher_task: Optional[asyncio.Task] = None
        os.makedirs(BRIDGE_DIR, exist_ok=True)

    # ------------------------------------------------------------------ AP plumbing
    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "Connected":
            self.slot_data = args.get("slot_data", {}) or {}
            seed = self.slot_data.get("seed_name") or self.seed_name or "seed"
            self.session = f"{seed}_{self.slot}"
            self.load_state()
            self.write_session()
            self.write_items()
            if self.slot_data.get("death_link"):
                asyncio.create_task(self.update_death_link(True))
            logger.info(f"Bridge folder: {BRIDGE_DIR}")
            logger.info("Start the game with the DrunkenGoddessRefluxAP mod installed; checks are picked up automatically.")
        elif cmd == "ReceivedItems":
            self.write_items()
        elif cmd == "RoomUpdate" and "checked_locations" in args:
            pass

    def on_deathlink(self, data: dict) -> None:
        super().on_deathlink(data)
        source = data.get("source", "someone")
        with open(os.path.join(BRIDGE_DIR, "deathlink.txt"), "a", encoding="utf-8") as f:
            f.write(f"{time.time()}|{source}\n")

    def run_gui(self) -> None:
        from kvui import GameManager

        class DGRManager(GameManager):
            logging_pairs = [("Client", "Archipelago")]
            base_title = "Archipelago Drunken Goddess Reflux Client"

        self.ui = DGRManager(self)
        self.ui_task = asyncio.create_task(self.ui.async_run(), name="UI")

    # ------------------------------------------------------------------ bridge files
    def _state_path(self) -> str:
        return os.path.join(BRIDGE_DIR, f"bridge_state_{self.session}.json")

    def load_state(self) -> None:
        self.battle_wins = 0
        self.sent_keys = set()
        self.checks_offset = 0
        try:
            with open(self._state_path(), encoding="utf-8") as f:
                st = json.load(f)
            self.battle_wins = int(st.get("battle_wins", 0))
            self.sent_keys = set(st.get("sent_keys", []))
        except (OSError, ValueError):
            pass

    def save_state(self) -> None:
        _atomic_write(self._state_path(), json.dumps({"battle_wins": self.battle_wins, "sent_keys": sorted(self.sent_keys)}))

    def write_session(self) -> None:
        sd = self.slot_data
        lines = [
            f"session={self.session}",
            f"slot_name={self.auth}",
            f"world_version={WORLD_VERSION}",
            f"gate_tricks=1",
            f"gate_drinks=1",
            f"shuffle_key_items={int(bool(sd.get('shuffle_key_items', 1)))}",
            f"death_link={int(bool(sd.get('death_link', 0)))}",
            "starting=" + ",".join(list(sd.get("starting_trick_keys", [])) + list(sd.get("starting_drink_keys", []))),
        ]
        _atomic_write(os.path.join(BRIDGE_DIR, "session.txt"), "\n".join(lines) + "\n")

    def write_items(self) -> None:
        if not self.session:
            return
        lines = [self.session]
        for index, net_item in enumerate(self.items_received, start=1):
            name = self.item_names.lookup_in_game(net_item.item)
            key = ITEM_KEY.get(name)
            if not key:
                continue
            sender = self.player_names.get(net_item.player, "?")
            lines.append(f"{index}|{key}|{name}|{sender}")
        _atomic_write(os.path.join(BRIDGE_DIR, "items.txt"), "\n".join(lines) + "\n")

    def read_status(self) -> str:
        try:
            with open(os.path.join(BRIDGE_DIR, "status.txt"), encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return ""

    # ------------------------------------------------------------------ events from the mod
    def _locations_for_event(self, key: str) -> List[str]:
        """Translate one mod event key into zero or more location names."""
        if key in LOCATION_BY_KEY:
            return [LOCATION_BY_KEY[key]]
        kind, _, raw = key.partition(":")
        raw_l = raw.lower()
        if kind == "ending":
            n = _digits(raw)
            return [LOCATION_BY_KEY[f"ending:{n}"]] if n is not None and f"ending:{n}" in LOCATION_BY_KEY else []
        if kind in ("trick_used", "drink_unlocked", "battle_win_level"):
            n = _digits(raw)
            k = f"{kind}:{n}"
            return [LOCATION_BY_KEY[k]] if k in LOCATION_BY_KEY else []
        if kind == "soul":
            return [name for suffix, name in _SOUL_KEYS.items() if suffix in raw_l or raw_l in suffix]
        if kind == "key_item":
            return [name for suffix, name in _KEY_ITEM_KEYS.items() if suffix in raw_l]
        if kind == "coins":
            n = _digits(raw) or 0
            return [LOCATION_BY_KEY[f"coins:{t}"] for t in _COIN_THRESHOLDS if n >= t]
        if kind == "rabbit":
            return [LOCATION_BY_KEY["rabbit:1"]]
        return []

    async def handle_event(self, key: str) -> None:
        names: List[str] = []
        if key == "death":
            if "DeathLink" in self.tags and time.time() - self.last_death_sent > 5:
                self.last_death_sent = time.time()
                await self.send_death(f"{self.auth} vomited out their soul in Pandemonium.")
            return
        if key.startswith("battle_win"):
            if key not in self.sent_keys:  # each battle_win event (with its timestamp suffix) counts once
                self.battle_wins += 1
                names += [LOCATION_BY_KEY[f"battle_wins:{n}"] for n in range(1, min(self.battle_wins, _BATTLE_WIN_MAX) + 1)]
                self.sent_keys.add(key)
            lvl_key = key.split("@")[0]
            names += self._locations_for_event(lvl_key.replace("battle_win:", "battle_win_level:"))
        elif key.startswith("battle_lose") or key.startswith("achievement:") or key.startswith("info:"):
            logger.debug(f"mod event: {key}")
            return
        else:
            names = self._locations_for_event(key)
            self.sent_keys.add(key)
        if not names:
            if key not in self.unknown_events:
                self.unknown_events.add(key)
                logger.info(f"Unknown event from the mod (no location mapped): {key}")
            return
        ids = [LOCATION_TABLE[n]["id"] for n in names if n in LOCATION_TABLE]
        new_ids = [i for i in ids if i in self.missing_locations]
        if new_ids:
            logger.info("Check: " + ", ".join(n for n in names if LOCATION_TABLE[n]["id"] in new_ids))
            await self.check_locations(new_ids)
        self.save_state()
        await self.maybe_goal()

    async def maybe_goal(self) -> None:
        if self.finished_game:
            return
        need = int(self.slot_data.get("required_endings", 1) or 1)
        endings = sum(1 for k in self.sent_keys if k.startswith("ending:") and self._locations_for_event(k))
        if endings >= need:
            self.finished_game = True
            await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
            logger.info("Goal reached! Sent victory to the server.")

    async def poll_checks(self) -> None:
        path = os.path.join(BRIDGE_DIR, "checks.log")
        try:
            size = os.path.getsize(path)
        except OSError:
            return
        if size < self.checks_offset:
            self.checks_offset = 0  # the mod rotated/cleared the file
        if size == self.checks_offset:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(self.checks_offset)
            chunk = f.read()
            self.checks_offset = f.tell()
        for line in chunk.splitlines():
            line = line.strip()
            if not line or "|" not in line:
                continue
            session, _, key = line.partition("|")
            if session != self.session:
                continue
            await self.handle_event(key)


async def file_watcher(ctx: DGRContext) -> None:
    while not ctx.exit_event.is_set():
        try:
            if ctx.session and ctx.server and ctx.slot:
                await ctx.poll_checks()
        except Exception as exc:  # keep the watcher alive
            logger.exception(exc)
        await asyncio.sleep(POLL_SECONDS)


def launch(*launch_args: str) -> None:
    async def main(args) -> None:
        ctx = DGRContext(args.connect, args.password)
        if args.name:
            ctx.auth = args.name
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()
        ctx.watcher_task = asyncio.create_task(file_watcher(ctx), name="bridge watcher")
        await ctx.exit_event.wait()
        ctx.server_address = None
        await ctx.shutdown()

    Utils.init_logging("DrunkenGoddessRefluxClient", exception_logger="Client")
    parser = get_base_parser(description="Drunken Goddess Reflux bridge client for Archipelago.")
    parser.add_argument("--name", default=None, help="slot name (skips the prompt)")
    args = parser.parse_args(launch_args)
    import colorama
    colorama.just_fix_windows_console()
    asyncio.run(main(args))
    colorama.deinit()


if __name__ == "__main__":
    launch()
