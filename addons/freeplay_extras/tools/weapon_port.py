#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Port chosen weapons from the Ermak.Redemption pack into the addon.
Core is never edited: new sections go to addon files, existing core sections stay as they are.
  python3 -I weapon_port.py --src <pack root> --addon <addon root> [--dry]
Also REPLACES every core weapon section that has the same name in the pack (config block, models, anims,
textures, sounds); core icons, names, descriptions and upgrade lists are kept.
Writes: gamedata/configs/weapons/fp_wpn_sounds.ltx, fp_weapons_ermak.ltx, text/rus/fp_weapons.xml,
        copies models/animations/textures/sounds, docs/weapon_pack_manifest.md.
Run again after changing WEAPONS; generated files are overwritten."""
import re, argparse, glob, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from weapon_footprint import parse_ltx, chain, get, ogf_textures, CP

# section -> (hud section, flatten_from_parent)
WEAPONS = {
    "wpn_m1891": None,             # ONE rifle: the PU scope is an attachable item (SCOPES), not a second weapon section
    "wpn_aek971": None, "wpn_vepr": None,
    "wpn_ak74u_up": None,          # inherits core wpn_ak74u / wpn_ak74u_hud (less duplication)
}
# attachable scope items taken from the pack: new section name -> pack section (class WP_SCOPE); model, texture and
# name strings are copied too. The weapon points at it with scope_name (OVERRIDE), icon: icon_port.json
SCOPES = {"wpn_addon_scope_pu": "pu"}
OVERRIDE = {"wpn_m1891": {"scope_status": "2", "scope_name": "wpn_addon_scope_pu", "scope_zoom_factor": "19",
                          "scope_x": "122", "scope_y": "3"}}   # scope_x/y: overlay offset on the weapon icon (pack values)
# pack groups missing in core -> use the groups of the core weapon with the same scheme
UPGRADES_OVERRIDE = {}
KEEP_KEYS = ("inv_grid_x", "inv_grid_y", "inv_grid_width", "inv_grid_height", "upgrades", "installed_upgrades",
             "upgrade_scheme", "inv_name", "inv_name_short", "description", "scope_name")
def fix_parents(text):
    """weapons of this pack get identity_immunities as the first parent like every weapon of the base game
    (the engine reads immunities_sect of a weapon: "Can't find variable immunities_sect in [wpn_aek971]", b36 log)"""
    return re.sub(r"(?m)^(\[wpn_[\w-]+\]:)(weapon_probability)", r"\1identity_immunities,\2", text)

BASE_PARENTS = {"weapon_probability", "default_weapon_params", "identity_immunities", "hud_base"}


def fields(secs, name, flat_from=None):
    own = dict(secs[name]["f"])
    if flat_from:
        base = dict(secs[flat_from]["f"]); base.update(own); own = base
    return own


def emit(secs, name, parents, f, drop=()):
    out = ["[%s]%s" % (name, (":" + ",".join(parents)) if parents else "")]
    for k, v in f.items():
        if k in drop:
            continue
        if k.startswith("$") and not v.startswith('"'):
            v = '"%s"' % v
        out.append("%s = %s" % (k, v))
    return "\r\n".join(out) + "\r\n"


def raw_blocks(path):
    """section name -> list of raw byte lines (header included), file order"""
    res, cur = {}, None
    for ln in open(path, "rb").read().split(b"\n"):
        m = re.match(rb"^\s*\[([^\]]+)\]", ln)
        if m:
            cur = m.group(1).decode(CP); res[cur] = []
        if cur:
            res[cur].append(ln.rstrip(b"\r"))
    return res


def replace_in_file(core_path, pack_secs_raw, repl, pre=None):
    """core file bytes with blocks of `repl` swapped for pack blocks; KEEP_KEYS lines come from the core block"""
    out, lines, i = [], open(core_path, "rb").read().split(b"\n"), 0
    keyre = re.compile(rb"^\s*(" + b"|".join(k.encode() for k in KEEP_KEYS) + rb")\s*=")
    blocks, cur = [], None
    for ln in lines:
        m = re.match(rb"^\s*\[([^\]]+)\]", ln)
        if m or cur is None:
            cur = [m.group(1).decode(CP) if m else None, []]; blocks.append(cur)
        cur[1].append(ln)
    for name, body in blocks:
        for pb in (pre or {}).get(name, []):
            out += [l + b"\r\n" for l in pb] + [b"\r\n"]
        if name in repl:
            kept = [l.rstrip(b"\r") for l in body if keyre.match(l)]
            new = [l for l in pack_secs_raw[name] if not keyre.match(l)]
            while new and not new[-1].strip():
                new.pop()
            out += [l + b"\r\n" for l in new + kept] + [b"\r\n"]
        else:
            out.append(b"\n".join(body) + (b"\n" if body is not blocks[-1][1] else b""))
    return b"".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--addon", required=True); ap.add_argument("--dry", action="store_true")
    ap.add_argument("--replace-core", action="store_true", help="also swap same-named core weapons for the pack ones (NOT the default: the base weapon pack is Last-Raid, see lr_import.py)")
    a = ap.parse_args()
    S = parse_ltx(a.src)
    core = parse_ltx(os.path.join(os.path.dirname(a.addon.rstrip("/")), "..", "gamedata"))
    wdir = os.path.join(a.addon, "gamedata", "configs", "weapons")
    blocks, snd_secs, sections = [], [], set()
    snd, texts, files, notes = set(), set(), {}, []

    coreall = parse_ltx(os.path.join(a.addon, "..", "..", "gamedata"))
    emitted = set()
    # sections the core refers to as parents but does not define in the repo live in the base game: never redefine them
    base_known = set()
    for cf in glob.glob(os.path.join(a.addon, "..", "..", "gamedata", "configs", "**", "*.ltx"), recursive=True):
        for ln in open(cf, encoding=CP, errors="replace"):
            m = re.match(r"^\s*\[[^\]]+\]\s*:\s*([^;]+)", ln)
            if m:
                base_known.update(x.strip() for x in m.group(1).split(",") if x.strip())
    base_known = {x for x in base_known if x not in coreall}

    late = []   # pack-only sections that inherit (directly or not) a core/replaced weapon: must come after it

    def is_late(c):
        return c in S and any(p in coreall or p in allw or is_late(p) for p in S[c]["p"])

    def need(c):
        if c in coreall or c in base_known or c in BASE_PARENTS or c in allw or c in emitted or c in snd_secs or c in late or c not in S:
            return
        for p in S[c]["p"]:
            need(p)
        (late if is_late(c) else snd_secs).append(c)

    def add_file(rel, why):
        sp = os.path.join(a.src, rel)
        if os.path.isfile(sp):
            files[rel] = why
        else:
            notes.append("MISSING in pack: %s (%s)" % (rel, why))

    REPL = sorted(k for k in coreall if str(get(coreall, k, "class")).startswith("WP_") and k in S) if a.replace_core else []
    for k in REPL:
        assert get(coreall, k, "class") == get(S, k, "class"), "class differs: " + k
    allw = dict(WEAPONS); allw.update({k: None for k in REPL if k not in WEAPONS})
    for w, flat in allw.items():
        hud = get(S, w, "hud") or (get(S, flat, "hud") if flat else None)
        for sec, fl in ((w, flat), (hud, flat + "_hud" if flat else None)):
            if not sec:
                continue
            if fl and fl not in S:
                fl = None
            f = fields(S, sec, fl)
            parents = list(S[fl]["p"]) if fl else list(S[sec]["p"])
            for p in parents:
                if p not in BASE_PARENTS and p not in S[w]["p"] + ["wpn_m1891", "wpn_m1891_hud"]:
                    pass
            if sec in OVERRIDE:
                f.update(OVERRIDE[sec])
            if sec == w and w in UPGRADES_OVERRIDE:
                f["upgrades"] = UPGRADES_OVERRIDE[w]
            if w in WEAPONS or (sec != w and sec not in coreall):
                blocks.append(emit(S, sec, parents, f))
                emitted.add(sec)
            if w in WEAPONS:
                for k in ("inv_name", "inv_name_short", "description"):
                    if k in f:
                        texts.add(f[k])
            sections.add(sec)
            # sound sets of parents
            for p in parents:
                need(p)
            for k, v in f.items():
                if k.startswith("snd_") and v and not v.startswith("$"):
                    snd.add(v.split(",")[0].strip().replace("\\", "/"))
            if sec == w:
                vis = (f.get("visual") or get(S, sec, "visual") or "").replace("\\", "/")
                vis += "" if vis.endswith(".ogf") else ".ogf"
                add_file("meshes/" + vis, w + " model")
            else:
                hv = (f.get("item_visual") or f.get("visual") or get(S, sec, "item_visual") or get(S, sec, "visual") or "").replace("\\", "/")
                hv += "" if hv.endswith(".ogf") else ".ogf"
                add_file("meshes/" + hv, sec + " hud model")
    for new, src_sec in SCOPES.items():
        f = fields(S, src_sec)
        blocks.append(emit(S, new, ["identity_immunities"], f))
        for k in ("inv_name", "description"):
            texts.add(f[k])
        vis = f["visual"].replace("\\", "/")
        add_file("meshes/" + vis + (".ogf" if not vis.endswith(".ogf") else ""), new + " model")
        sections.add(new)
    # sound parents also inherit sound fields
    sblocks = []
    for c in snd_secs:
        sblocks.append(emit(S, c, S[c]["p"], dict(S[c]["f"])))
        for k, v in S[c]["f"].items():
            if k.startswith("snd_") and v and not v.startswith("$"):
                snd.add(v.split(",")[0].strip().replace("\\", "/"))
    # animations and textures from the models
    for rel in list(files):
        if not rel.endswith(".ogf"):
            continue
        data = open(os.path.join(a.src, rel), "rb").read()
        for m in re.finditer(rb"dynamics\\weapons\\[a-z0-9_\-]+\\[a-z0-9_\-]+", data, re.I):
            add_file("meshes/" + m.group(0).decode().replace("\\", "/") + ".omf", "animation of " + os.path.basename(rel))
        for t in ogf_textures(os.path.join(a.src, rel)):
            for suf in ("", "_bump", "_bump#"):
                tp = "textures/" + t.replace("\\", "/") + suf + ".dds"
                if os.path.isfile(os.path.join(a.src, tp)):
                    files[tp] = "texture of " + os.path.basename(rel)
    sndidx = [os.path.relpath(x, a.src) for x in glob.glob(os.path.join(a.src, "sounds", "**", "*.ogg"), recursive=True)]
    for sn in sorted(snd):
        d, b = os.path.split(sn)
        cands = [x for x in sndidx if re.fullmatch(re.escape(("sounds/" + sn).lower()) + r"[0-9]*\.ogg", x.lower().replace("\\", "/"))]
        cands = [os.path.join(a.src, x) for x in cands]
        if not cands:
            notes.append("MISSING sound: " + sn)
        for c in cands:
            files[os.path.relpath(c, a.src).replace("\\", "/")] = "sound"
    # text strings (raw blocks, cp1251)
    xml = {}
    for p in glob.glob(os.path.join(a.src, "configs", "text", "rus", "*.xml")):
        t = open(p, encoding=CP, errors="replace").read()
        for m in re.finditer(r'<string\s+id="([^"]+)">.*?</string>', t, re.S):
            xml.setdefault(m.group(1), m.group(0))
    tx = ['<?xml version="1.0" encoding="windows-1251" ?>', "<!-- Weapon names from Ermak.Redemption (STWP_CS). Adaptation SRP Freeplay: Eon -->", "<string_table>"]
    for t in sorted(texts):
        if t in xml:
            tx.append("\t" + re.sub(r"\r?\n\s*", "\r\n\t\t", xml[t]).replace("\r\n\t\t</string>", "\r\n\t</string>"))
        else:
            notes.append("MISSING text id: " + t)
    tx.append("</string_table>")
    head = "; GENERATED by tools/weapon_port.py from Ermak.Redemption (STWP_CS). Do not edit by hand.\r\n\r\n"
    if a.dry:
        print("sections:", sorted(sections), "\nsound sets:", snd_secs, "\nfiles:", len(files), "notes:", notes); return
    os.makedirs(wdir, exist_ok=True)
    open(os.path.join(wdir, "fp_wpn_sounds.ltx"), "w", encoding=CP, newline="").write(head + "\r\n".join(sblocks))
    open(os.path.join(wdir, "fp_weapons_ermak.ltx"), "w", encoding=CP, newline="").write(fix_parents(head + "\r\n".join(blocks)))
    open(os.path.join(a.addon, "gamedata", "configs", "text", "rus", "fp_weapons.xml"), "w", encoding=CP, newline="").write("\r\n".join(tx) + "\r\n")
    # replace core blocks by pack blocks, file by file (core files are copied into the addon with the swap)
    repl_names = set(REPL) | {get(S, k, "hud") for k in REPL if get(S, k, "hud")}
    byfile, rawcache, used_late = {}, {}, set()
    for n in sorted(repl_names):
        if n not in coreall:
            notes.append("hud/section not in core, not replaced: " + n); continue
        byfile.setdefault(coreall[n]["file"], set()).add(n)
    for cf, names in sorted(byfile.items()):
        pack_raw = {}
        for n in names:
            pf = S[n]["file"]
            if pf not in rawcache:
                rawcache[pf] = raw_blocks(os.path.join(a.src, pf))
            pack_raw[n] = rawcache[pf][n]
        pre = {}
        for n in sorted(names):
            for lc in late:
                if lc not in used_late and any(lc in chain(S, pp) for pp in S[n]["p"]):
                    pre.setdefault(n, []).append(rawcache.setdefault(S[lc]["file"], raw_blocks(os.path.join(a.src, S[lc]["file"])))[lc])
                    used_late.add(lc)
        data = replace_in_file(os.path.join(a.addon, "..", "..", "gamedata", cf), pack_raw, names, pre)
        dst = os.path.join(a.addon, "gamedata", cf)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(data)
    rest = [lc for lc in late if lc not in used_late]
    for lc in reversed(rest):
        rawb = rawcache.setdefault(S[lc]["file"], raw_blocks(os.path.join(a.src, S[lc]["file"])))[lc]
        blocks.insert(0, "\r\n".join(l.decode(CP) for l in rawb).rstrip() + "\r\n")
    open(os.path.join(wdir, "fp_weapons_ermak.ltx"), "w", encoding=CP, newline="").write(fix_parents(head + "\r\n".join(blocks)))
    tot, md = 0, ["# Weapon pack manifest (generated)\n", "| file | size | what |", "|---|---|---|"]
    for rel, why in sorted(files.items()):
        dst = os.path.join(a.addon, "gamedata", rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(a.src, rel), dst)
        sz = os.path.getsize(dst); tot += sz
        md.append("| %s | %.2f MB | %s |" % (rel, sz / 2**20, why))
    md += ["", "Total: %.1f MB in %d files." % (tot / 2**20, len(files)), ""] + ["- " + n for n in notes]
    open(os.path.join(a.addon, "docs", "weapon_pack_manifest.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    print("sections:", sorted(sections), "\nfiles %d, %.1f MB" % (len(files), tot / 2**20)); [print(n) for n in notes]
    if not a.dry:
        import weapon_fill   # keys that the pack takes from its own default_weapon_params (hit_impulse ...)
        weapon_fill.run(os.path.join(a.src, "configs"))


if __name__ == "__main__":
    main()
