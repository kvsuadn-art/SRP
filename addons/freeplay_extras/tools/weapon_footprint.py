#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
weapon_footprint.py - what a weapon of a weapon pack (STWP-style: configs/weapons, meshes, textures, sounds) needs.

    python3 weapon_footprint.py --src <pack root with configs/ meshes/ textures/ sounds/> wpn_vepr wpn_m1891 ...
                                [--md out.md] [--atlas <the pack's ui_icon_equipment.dds>]

For every weapon section it follows the parent chain and prints:
  * the sections to copy (weapon, scope variants, hud sections, sound sections, ammo, parents),
  * model files (ogf / omf) with sizes,
  * textures used by the models (found in the .ogf strings) with size, format, mip count and whether a bump pair exists,
  * sound files used by the sound sections,
  * the icon cell (inv_grid) and the ammo types with their own icons,
  * references that are missing in the pack.
Only reads; nothing is copied. Textures larger than 1024 and missing bumps are marked.
"""
import argparse, glob, os, re, struct, sys

CP = "cp1251"


def parse_ltx(src):
    secs = {}
    for p in glob.glob(os.path.join(src, "configs", "**", "*.ltx"), recursive=True):
        cur = None
        for line in open(p, encoding=CP, errors="replace"):
            s = line.split(";")[0].strip()
            m = re.match(r"^\[([^\]]+)\]\s*(?::\s*(.+))?", s)
            if m:
                cur = m.group(1)
                parents = [x.strip() for x in (m.group(2) or "").split(",") if x.strip()]
                secs.setdefault(cur, {"p": parents, "f": {}, "file": os.path.relpath(p, src)})
            elif cur and "=" in s:
                k, v = s.split("=", 1)
                secs[cur]["f"].setdefault(k.strip(), v.strip().strip('"'))
    return secs


def chain(secs, name, seen=None):
    seen = seen if seen is not None else []
    if name in seen or name not in secs:
        return seen
    seen.append(name)
    for p in secs[name]["p"]:
        chain(secs, p, seen)
    return seen


def get(secs, name, key):
    for s in chain(secs, name):
        if key in secs[s]["f"]:
            return secs[s]["f"][key]
    return None


def dds_info(p):
    try:
        b = open(p, "rb").read(128)
        h, w, _, _, mips = struct.unpack("<IIIII", b[12:32])
        return w, h, b[84:88].decode("ascii", "replace").strip("\x00"), max(1, mips)
    except Exception:
        return None


def ogf_textures(p):
    data = open(p, "rb").read()
    out = set()
    for m in re.finditer(rb"[A-Za-z0-9_\-\\/]{3,80}", data):
        s = m.group(0).decode("ascii", "replace").lower()
        if (s.startswith("wpn\\") or s.startswith("wpn/")) and not s.endswith("_lod"):
            out.add(s.replace("/", "\\"))
    return sorted(out)


def variants(secs, weapon):
    """the weapon section and its descendants (scope variants wpn_x_kobra ...) with their hud sections"""
    res = [weapon]
    for k, v in secs.items():
        if k != weapon and weapon in chain(secs, k)[1:] and "ammo_class" in "".join(chain(secs, k)) or (k.startswith(weapon + "_") and weapon in v["p"]):
            if k not in res and not k.endswith("_hud"):
                res.append(k)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--md")
    ap.add_argument("weapons", nargs="+")
    a = ap.parse_args()
    secs = parse_ltx(a.src)
    out, grand = [], 0
    for w in a.weapons:
        if w not in secs:
            out.append("## %s\n\nNOT FOUND in the pack\n" % w)
            continue
        vs = [x for x in secs if x == w or (x.startswith(w + "_") and not x.endswith("_hud") and w in chain(secs, x)[1:])]
        to_copy, files, miss = set(), {}, []
        for v in vs:
            for s in chain(secs, v):
                to_copy.add(s)
            hud = get(secs, v, "hud")
            if hud:
                for s in chain(secs, hud):
                    to_copy.add(s)
            for key in ("visual",):
                vis = get(secs, v, key)
                if vis:
                    files["meshes/" + vis.replace("\\", "/")] = True
            if hud:
                for key in ("item_visual", "visual"):
                    hv = get(secs, hud, key)
                    if hv:
                        files["meshes/" + hv.replace("\\", "/")] = True
        folder = None
        vis0 = get(secs, w, "visual")
        if vis0:
            folder = os.path.join(a.src, "meshes", os.path.dirname(vis0).replace("\\", "/"))
            if os.path.isdir(folder):
                for f in os.listdir(folder):
                    files[os.path.relpath(os.path.join(folder, f), a.src).replace("\\", "/")] = True
        # textures
        tex = {}
        for f in list(files):
            p = os.path.join(a.src, f)
            if f.endswith(".ogf") and os.path.isfile(p):
                for t in ogf_textures(p):
                    tex[t] = True
        # sounds of the sound sections
        snd = {}
        for s in sorted(to_copy):
            for k, v in secs[s]["f"].items():
                if k.startswith("snd_") and v:
                    base = v.split(",")[0].strip().replace("\\", "/")
                    hits = glob.glob(os.path.join(a.src, "sounds", base + "*.ogg"))
                    if hits:
                        for h in hits:
                            snd[os.path.relpath(h, a.src).replace("\\", "/")] = os.path.getsize(h)
                    elif base and not base.startswith("$"):
                        miss.append("sound %s (%s.%s)" % (base, s, k))
        ammo = get(secs, w, "ammo_class") or ""
        grid = tuple(get(secs, w, k) for k in ("inv_grid_x", "inv_grid_y", "inv_grid_width", "inv_grid_height"))
        lines = ["## %s" % w, ""]
        lines.append("section file: `%s`; variants: %s; ammo: %s; icon cell (x,y,w,h): %s" % (secs[w]["file"], ", ".join(vs), ammo, grid))
        lines.append("")
        lines.append("sections to copy (%d): %s" % (len(to_copy), ", ".join(sorted(to_copy))))
        lines.append("")
        lines.append("| kind | file | size | note |")
        lines.append("|---|---|---|---|")
        tot = 0
        for f in sorted(files):
            p = os.path.join(a.src, f)
            if os.path.isfile(p):
                sz = os.path.getsize(p); tot += sz
                lines.append("| model | %s | %.2f MB | |" % (f, sz / 2**20))
            elif not os.path.isdir(p):
                miss.append("model " + f)
        for t in sorted(tex):
            base = os.path.join(a.src, "textures", t.replace("\\", "/"))
            for suffix in ("", "_bump", "_bump#"):
                p = base + suffix + ".dds"
                if os.path.exists(p):
                    info = dds_info(p); sz = os.path.getsize(p); tot += sz
                    note = ""
                    if info and max(info[0], info[1]) > 1024:
                        note = "LARGE"
                    lines.append("| texture | %s | %.2f MB | %dx%d %s mips %d %s |" % (os.path.relpath(p, a.src).replace("\\", "/"), sz / 2**20, info[0], info[1], info[2], info[3], note))
                elif suffix == "":
                    miss.append("texture " + t)
            if not os.path.exists(base + "_bump.dds") and os.path.exists(base + ".dds"):
                lines.append("| | %s | | no bump pair |" % t.replace("\\", "/"))
        for f, sz in sorted(snd.items()):
            tot += sz
            lines.append("| sound | %s | %.2f MB | |" % (f, sz / 2**20))
        lines += ["", "total files: %.1f MB" % (tot / 2**20)]
        if miss:
            lines += ["", "missing references (%d): %s" % (len(miss), "; ".join(sorted(set(miss))[:20]))]
        lines.append("")
        grand += tot
        out.append("\n".join(lines))
    out.append("**Total for %d weapons: %.1f MB**\n" % (len(a.weapons), grand / 2**20))
    text = "\n".join(out)
    if a.md:
        open(a.md, "w", encoding="utf-8", newline="\n").write(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
