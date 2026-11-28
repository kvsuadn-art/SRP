#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Import the base weapon pack (first Ermak, Last-Raid/gamedata) into the addon.
The pack keeps the vanilla CS file layout and section names, so whole files replace core ones:
  configs/weapons/**, configs/text/rus/st_items_weapons.xml,
  meshes/dynamics/weapons/**, textures/wpn/**, sounds/weapons/**,
  icons: weapon/ammo/addon cells of ui_icon_equipment.dds are pasted from the pack atlas into the addon atlas.
Not imported (SRP differs, kept from core): ui/inventory_upgrade*.xml, misc/inventory_upgrades.ltx.
usage: python3 -I lr_import.py --src <Last-Raid/gamedata> --addon <addon root> [--dry]"""
import argparse, json, os, shutil, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from weapon_footprint import parse_ltx

CELL = 50
TREES = ["configs/weapons", "meshes/dynamics/weapons", "textures/wpn", "sounds/weapons",
         "meshes/dynamics/devices/dev_binoculars", "meshes/dynamics/devices/dev_bolt"]   # items of w_binoc.ltx / w_bolt.ltx live outside weapons/
SKIP_NAMES = {"thumbs.db", "desktop.ini", ".ds_store"}   # *.db is an ARCHIVE extension for X-Ray: Thumbs.db crashes CLocatorAPI::LoadArchive
SKIP_EXT = {".thm", ".db", ".bak", ".tmp"}      # .thm are editor-only files
FILES = ["configs/text/rus/st_items_weapons.xml"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--addon", required=True); ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    dst_root = os.path.join(a.addon, "gamedata")
    atlas = os.path.join(dst_root, "textures", "ui", "ui_icon_equipment.dds")
    S = parse_ltx(a.src)
    cells = {}
    for k, v in S.items():
        if not v["file"].startswith("configs/weapons"):
            continue
        f = v["f"]
        try:
            cells[k] = tuple(int(f[x]) for x in ("inv_grid_x", "inv_grid_y", "inv_grid_width", "inv_grid_height"))
        except (KeyError, ValueError):
            pass
    ports = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon_port.json")))
    taken = [(e["to"][0], e["to"][1], e["from"][2], e["from"][3], e["name"]) for e in ports]
    clash = [(k, t[4]) for k, c in cells.items() for t in taken if not (c[0] + c[2] <= t[0] or t[0] + t[2] <= c[0] or c[1] + c[3] <= t[1] or t[1] + t[3] <= c[1])]
    print("icons from pack:", len(cells), "sections; clashes with our ported icons:", clash)
    if clash:
        sys.exit("stopped: pack icons overlap ported ones")
    n = 0
    for t in TREES:
        for dp, dn, fn in os.walk(os.path.join(a.src, t)):
            for f in fn:
                if f.lower() in SKIP_NAMES or os.path.splitext(f)[1].lower() in SKIP_EXT:
                    continue
                n += 1
                if not a.dry:
                    s = os.path.join(dp, f); d = os.path.join(dst_root, os.path.relpath(s, a.src))
                    os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(s, d)
    for f in FILES:
        n += 1
        if not a.dry:
            d = os.path.join(dst_root, f); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(os.path.join(a.src, f), d)
    print("files copied:", n)
    if not a.dry:
        apply_patches(dst_root)
    pack = Image.open(os.path.join(a.src, "textures", "ui", "ui_icon_equipment.dds")).convert("RGBA")
    mine = Image.open(atlas).convert("RGBA")
    assert pack.width == mine.width and pack.height <= mine.height, (pack.size, mine.size)   # addon atlas may be taller (grown by icon_port --height)
    for x, y, w, h in set(cells.values()):
        box = (x * CELL, y * CELL, (x + w) * CELL, (y + h) * CELL)
        mine.paste(pack.crop(box), box[:2])
    if not a.dry:
        mine.save(atlas, pixel_format="DXT3")
    print("atlas patched:", len(set(cells.values())), "cell groups")


# Fixes of known bugs of the pack itself, re-applied after every copy (the copy overwrites the files):
PATCHES = [("configs/weapons/w_wincheaster1300.ltx", b"= weapons\\toz34_shoot_both", b"= weapons\\toz34\\toz34_shoot_both")]
def apply_patches(dst_root):
    for rel, old, new in PATCHES:
        p = os.path.join(dst_root, rel)
        raw = open(p, "rb").read()
        if old in raw:
            open(p, "wb").write(raw.replace(old, new)); print("patched:", rel)

if __name__ == "__main__":
    main()
