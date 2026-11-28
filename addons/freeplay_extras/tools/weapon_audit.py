#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Completeness audit of chosen weapons from a pack (base sections only).
usage: python3 -I weapon_audit.py --src <pack root> --core <srp gamedata> wpn_vepr wpn_m1891 ...
For each weapon: parents (pack/core), models, hud, animations, textures, sounds, ammo, addons, text ids, upgrades.
Prints OK / MISSING per item, and a summary."""
import argparse, glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from weapon_footprint import parse_ltx, chain, get, ogf_textures, CP


def parse_text(src):
    ids = set()
    for p in glob.glob(os.path.join(src, "configs", "text", "**", "*.xml"), recursive=True):
        t = open(p, encoding=CP, errors="replace").read()
        ids.update(re.findall(r'<string\s+id\s*=\s*"([^"]+)"', t))
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--core", required=True)
    ap.add_argument("-v", action="store_true")
    ap.add_argument("weapons", nargs="+")
    a = ap.parse_args()
    pack = parse_ltx(a.src)
    core = parse_ltx(os.path.dirname(a.core.rstrip("/")) if False else a.core)
    secs = dict(core); secs.update(pack)
    txt = parse_text(a.src) | parse_text(a.core)
    uixml = set()
    for p in glob.glob(os.path.join(a.src, "configs", "ui", "*upgrade*.xml")) + glob.glob(os.path.join(a.core, "configs", "ui", "*upgrade*.xml")):
        uixml.update(re.findall(r"(upgrade_scheme_\w+)", open(p, encoding=CP, errors="replace").read()))
    low = {}
    for dp, dn, fn in os.walk(a.src):
        for f in fn:
            low[os.path.relpath(os.path.join(dp, f), a.src).replace("\\", "/").lower()] = 1
    def has(rel): return rel.replace("\\", "/").lower() in low
    bad_total = 0
    for w in a.weapons:
        miss, rows = [], []
        def chk(kind, what, ok, note=""):
            rows.append((kind, what, "OK" if ok else "MISSING", note))
            if not ok: miss.append(what)
        if w not in secs:
            print("## %s\nNOT FOUND\n" % w); bad_total += 1; continue
        for s in chain(secs, w):
            chk("section", s, s in secs, "pack" if s in pack else "core")
        vis = (get(secs, w, "visual") or "").replace("\\", "/")
        if vis: chk("model", "meshes/" + vis, has("meshes/" + vis))
        hud = get(secs, w, "hud")
        hv = ((get(secs, hud, "item_visual") or get(secs, hud, "visual")) if hud else "") or ""
        hv = hv.replace("\\", "/")
        if hv: chk("hud", "meshes/" + hv, has("meshes/" + hv))
        folder = os.path.dirname(vis).replace("\\", "/") if vis else ""
        oms = [f for f in low if f.startswith("meshes/" + folder.lower() + "/") and f.endswith(".omf")]
        chk("anim", folder + "/*.omf", bool(oms), "%d files" % len(oms))
        tex = set()
        for m in (vis, hv):
            if m and has("meshes/" + m):
                tex.update(ogf_textures(os.path.join(a.src, "meshes", m.replace("\\", "/"))))
        for t in sorted(tex):
            chk("texture", "textures/" + t.replace("\\", "/") + ".dds", has("textures/" + t + ".dds"))
        snd = set()
        for s in chain(secs, w):
            for k, v in secs[s]["f"].items():
                if k.startswith("snd_") and v and not v.startswith("$"):
                    snd.add(v.split(",")[0].strip().replace("\\", "/"))
        for sn in sorted(snd):
            ok = has("sounds/" + sn + ".ogg") or any(f.startswith("sounds/" + sn.lower() + "1") or f.startswith("sounds/" + sn.lower() + "_") for f in low)
            chk("sound", "sounds/" + sn + ".ogg", ok)
        for k in ("ammo_class", "grenade_class"):
            v = get(secs, w, k)
            for am in [x.strip() for x in (v or "").split(",") if x.strip()]:
                chk("ammo", am, am in secs, "pack" if am in pack else "core")
                if am in secs:
                    av = get(secs, am, "visual")
                    if av and am in pack: chk("ammo model", "meshes/" + av, has("meshes/" + av) or av.startswith("dynamics\\ammo") and False)
        for k in ("scope_name", "silencer_name", "grenade_launcher_name"):
            v = get(secs, w, k)
            if v and get(secs, w, k.replace("_name", "_status")) not in ("0", None):
                chk("addon", k + "=" + v, v in secs, "pack" if v in pack else "core")
                av = get(secs, v, "visual") if v in secs else None
                if av: chk("addon model", "meshes/" + av, has("meshes/" + av))
        for k in ("inv_name", "inv_name_short", "description"):
            v = get(secs, w, k)
            if v: chk("text", v, v in txt)
        ups = [x.strip() for x in (get(secs, w, "upgrades") or "").split(",") if x.strip()]
        for u in ups: chk("upgrade", u, u in secs, "pack" if u in pack else "core")
        sch = get(secs, w, "upgrade_scheme")
        if sch: chk("upgrade", sch, sch in secs or sch in uixml, "ui xml" if sch in uixml else "ltx")
        icon = [get(secs, w, k) for k in ("inv_grid_x", "inv_grid_y", "inv_grid_width", "inv_grid_height")]
        print("## %s  (file %s)  icon cell %s" % (w, secs[w]["file"], icon))
        for r in rows:
            if r[2] != "OK" or a.v: print("  %-11s %-8s %s %s" % r[:4][::1] if False else "  %-11s %-8s %s [%s]" % (r[0], r[2], r[1], r[3]))
        print("  -> %d checks, %d missing\n" % (len(rows), len(miss)))
        bad_total += len(miss)
    print("TOTAL missing: %d" % bad_total)


if __name__ == "__main__":
    main()
