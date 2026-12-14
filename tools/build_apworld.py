"""Regenerate world_data.json / ids.lua and pack dist/drunken_goddess_reflux.apworld."""
import os
import runpy
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD = "drunken_goddess_reflux"
SRC = os.path.join(ROOT, "apworld", WORLD)
DIST = os.path.join(ROOT, "dist")


def main() -> int:
    runpy.run_path(os.path.join(ROOT, "tools", "build_world_data.py"), run_name="build_world_data")["main"]()
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, WORLD + ".apworld")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, _dirs, files in os.walk(SRC):
            if "__pycache__" in folder:
                continue
            for f in files:
                if f.endswith(".pyc"):
                    continue
                full = os.path.join(folder, f)
                z.write(full, os.path.join(WORLD, os.path.relpath(full, SRC)).replace(os.sep, "/"))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
