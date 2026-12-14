"""End-to-end bridge test without the game: pretends to be the UE4SS mod.

NOTE: run this with a non-Store Python (python.org / uv). The Microsoft Store Python
virtualizes %LOCALAPPDATA%, so it cannot see the files the Archipelago client writes there.
The same events can be appended from PowerShell: Add-Content checks.log "<session>|ending:END01".

Requires a running Archipelago server and the Drunken Goddess Reflux Client connected to it.
Waits for session.txt, appends events to checks.log, then reports what came back in items.txt.
"""
import os
import sys
import time

BRIDGE = os.path.join(os.environ["LOCALAPPDATA"], "DrunkenGoddessRefluxAP")
EVENTS = ["ending:END01", "trick_used:2", "soul:SOULS_COMMON_PRIDE05", "key_item:KEY_GOLD", "coins:60", "rabbit:1",
          "drink_unlocked:20", "battle_win:1@1", "battle_win:1@2", "battle_win:2@3", "ending:END01", "death",
          "soul:Unique_Nothing99"]


def read(name):
    try:
        with open(os.path.join(BRIDGE, name), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


deadline = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 90)
session = None
while time.time() < deadline:
    for line in read("session.txt").splitlines():
        if line.startswith("session="):
            session = line.split("=", 1)[1]
    if session:
        break
    time.sleep(1)
if not session:
    print("FAIL: client never wrote session.txt"); sys.exit(1)
print("session:", session)
print("session.txt:\n" + read("session.txt"))
before = read("items.txt").count("\n")
with open(os.path.join(BRIDGE, "checks.log"), "a", encoding="utf-8") as f:
    for ev in EVENTS:
        f.write(f"{session}|{ev}\n")
print(f"appended {len(EVENTS)} events; items.txt lines before: {before}")
for _ in range(30):
    time.sleep(1)
    items = read("items.txt")
    if items.count("\n") - before >= 12:
        break
print("items.txt:\n" + items)
print("status.txt:", read("status.txt") or "(none; no mod running, expected)")
