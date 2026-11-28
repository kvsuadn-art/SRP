#!/usr/bin/env python3
# Freeplay extras: copies the sprite textures that gamedata/particles.xr points at and that are not in the game yet
# (base_files.txt) nor in the repo, from a pack checkout (default: the Last-Raid repo).
# Same detection as check_assets.py ("particle-texture"); both .dds and .thm are copied.
#
# Usage: python3 -I tools/particle_textures.py [--pack /path/to/last-raid/gamedata] [--dry]
import argparse, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON_GD = os.path.join(os.path.dirname(HERE), "gamedata")
CORE_GD = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "gamedata")


def norm(p):
    return p.replace("\\", "/").lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default="/home/claude/kvsuadn-art/last-raid/gamedata")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    base = {norm(l.strip()) for l in open(os.path.join(HERE, "base_files.txt"), encoding="utf8", errors="replace")}
    tex = set()
    data = open(os.path.join(ADDON_GD, "particles.xr"), "rb").read()
    for m in re.finditer(rb"particles\\[A-Za-z0-9_]+\x00([\x20-\x7e]+)\x00", data):
        for t in norm(m.group(1).decode("latin1")).split(","):   # distortion sprites carry two textures: "a,b"
            t = re.sub(r"\.(tga|bmp)$", "", t)       # the engine strips the extension of the stored name
            if len(t) >= 4:
                tex.add(t)
    copied, have, nopack = 0, 0, []
    pack_files = {}
    for d, _, fs in os.walk(os.path.join(a.pack, "textures")):
        for f in fs:
            full = os.path.join(d, f)
            pack_files[norm(os.path.relpath(full, a.pack))] = full
    for t in sorted(tex):
        rel = "textures/" + t + ".dds"
        if rel in base or os.path.isfile(os.path.join(ADDON_GD, rel)) or os.path.isfile(os.path.join(CORE_GD, rel)):
            have += 1
            continue
        if rel not in pack_files:
            nopack.append(t)
            continue
        for ext in (".dds", ".thm"):
            src = pack_files.get("textures/" + t + ext)
            if src:
                dst = os.path.join(ADDON_GD, "textures", *t.split("/")) + ext
                if not a.dry:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copyfile(src, dst)
        copied += 1
    print("textures in particles.xr: %d, already present: %d, copied: %d, not in the pack: %d" % (len(tex), have, copied, len(nopack)))
    for t in nopack:
        print("  not found anywhere:", t)


if __name__ == "__main__":
    main()
