#!/usr/bin/env python3
# Freeplay extras: reference map / pre-push check. Finds, BEFORE the game is started, the crashes of the kind
# "Can't find model file ...", "motion not found", "Can't open section ...", missing textures/sounds.
#
# What it does
#   1. Builds the file overlay: core gamedata (repo root) + addon gamedata (addon wins) + optional
#      tools/base_files.txt (list of files that exist in the BASE game but not in the repo, one relative path per line).
#   2. Collects references:
#        ltx : visual / hud-model keys, snd_* / *sound* keys (sounds\<v>.ogg), *.ogf|omf|dds|ogg values, parent sections
#        ogf : textures (chunk 2 inside children) and omf motion refs (chunk 0x13) of every .ogf
#        script/xml : string literals ending in .ogf/.omf/.dds/.ogg/.ltx, <texture>/<file_name>/<file> tags
#        hud : "hud = x" must have a section [x] with item_visual whose ogf exists
#   3. Reports references whose target is in neither core, addon nor base_files.txt (MISSING).
#      Only references that come from ADDON files are reported (core files are not ours).
#   4. Lock: tools/addon_files.lock lists every addon file accepted so far. A file that is in the lock but gone from the
#      tree is an accidental deletion (this is what broke b29-b31). Intentional removals: --accept-removed.
#
# Usage (from the repo root or anywhere):
#   python3 -I addons/freeplay_extras/tools/check_assets.py            # exit 1 on MISSING refs or lost files
#   ... --update-lock         # after a reviewed change: refresh the lock (adds new files, keeps removals as errors)
#   ... --accept-removed      # with --update-lock: also forget files that were removed on purpose
#   ... --all                 # also print refs that are covered by base_files.txt / are known-missing (tools/assets_known.txt)
# Known false positives (files of the base game that are not in the repo) go to tools/assets_known.txt, one path per line.
# Adaptation for SRP Freeplay: Eon
import os, re, struct, sys, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON_ROOT = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(ADDON_ROOT))
if "--repo" in sys.argv:                       # check another checkout (used to build the baseline from a known-good commit)
    REPO = os.path.abspath(sys.argv[sys.argv.index("--repo") + 1])
    ADDON_ROOT = os.path.join(REPO, "addons", "freeplay_extras")
ADDON_GD = os.path.join(ADDON_ROOT, "gamedata")
CORE_GD = os.path.join(REPO, "gamedata")
LOCK = os.path.join(HERE, "addon_files.lock")
KNOWN = os.path.join(HERE, "assets_known.txt")
BASEF = os.path.join(HERE, "base_files.txt")
BASEP = os.path.join(HERE, "base_particles.txt")   # from: particles_merge.py --list <base particles.xr>
BASES = os.path.join(HERE, "base_sections.txt")   # from dump_base_game.ps1

def norm(p):
    return p.replace("\\", "/").strip().strip('"').lower()

def walk(root):
    out = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            full = os.path.join(d, f)
            out[norm(os.path.relpath(full, root))] = full
    return out

def readlines(path):
    if not os.path.isfile(path):
        return []
    return [l.strip() for l in open(path, encoding="utf8", errors="replace") if l.strip() and not l.startswith("#")]

# ---------- ogf ----------
def ogf_refs(path):
    """returns (textures, motion_refs) of an ogf; tolerant to broken files"""
    try:
        b = open(path, "rb").read()
    except OSError:
        return [], []
    tex, omf = [], []
    def zs(data):
        return [s.decode("latin1") for s in data.split(b"\0") if s]
    def walkc(o, e, depth):
        while o + 8 <= e:
            cid, size = struct.unpack_from("<II", b, o)
            cid &= 0x7fffffff
            body = b[o + 8:o + 8 + size]
            if size > e - o - 8:
                return
            if cid == 2 and depth >= 1:
                t = zs(body)
                if t:
                    tex.append(t[0])
            elif cid == 0x13:
                omf.extend(x for s_ in zs(body) for x in s_.split(","))
            elif cid == 0x16 and depth == 0 and len(body) > 4:        # newer ogf: count + strings
                omf.extend(zs(body[4:]))
            elif cid == 9 and depth < 3:
                walkc(o + 8, o + 8 + size, depth + 1)
            elif depth >= 1 and cid >= 0 and size > 8 and cid < 64 and cid not in (2,):
                pass
            o += 8 + size
    walkc(0, len(b), 0)
    # children of OGF_CHILDREN are numbered chunks that themselves contain chunk lists
    def sub(o, e):
        while o + 8 <= e:
            cid, size = struct.unpack_from("<II", b, o)
            if size > e - o - 8:
                return
            body_o = o + 8
            inner = body_o
            # numbered child: its payload is a chunk list
            i = 0
            while inner + 8 <= body_o + size:
                c2, s2 = struct.unpack_from("<II", b, inner)
                c2 &= 0x7fffffff
                if s2 > body_o + size - inner - 8:
                    break
                if c2 == 2:
                    t = zs(b[inner + 8:inner + 8 + s2])
                    if t:
                        tex.append(t[0])
                inner += 8 + s2
            o += 8 + size
    o = 0
    while o + 8 <= len(b):
        cid, size = struct.unpack_from("<II", b, o)
        if (cid & 0x7fffffff) == 9:
            sub(o + 8, o + 8 + size)
        o += 8 + size
        if size > len(b):
            break
    # a model may have its texture directly in the top-level chunk 2 (no children)
    o = 0
    while o + 8 <= len(b):
        cid, size = struct.unpack_from("<II", b, o)
        if (cid & 0x7fffffff) == 2:
            t = zs(b[o + 8:o + 8 + size])
            if t:
                tex.append(t[0])
        o += 8 + size
        if size > len(b):
            break
    return sorted(set(tex)), sorted(set(omf))

# ---------- ltx ----------
SEC = re.compile(r"^\s*\[([^\]]+)\]\s*(?::\s*([^;]*))?")
KV = re.compile(r"^\s*([^=;\s][^=]*?)\s*=\s*(.*?)\s*$")
def parse_ltx(path):
    secs = []
    cur = None
    try:
        lines = open(path, encoding="cp1251", errors="replace").read().splitlines()
    except OSError:
        return secs
    for n, line in enumerate(lines, 1):
        line = line.split(";", 1)[0]
        m = SEC.match(line)
        if m:
            parents = [p.strip() for p in (m.group(2) or "").split(",") if p.strip()]
            cur = {"name": m.group(1).strip(), "parents": parents, "kv": {}, "line": n}
            secs.append(cur)
            continue
        if cur is not None:
            m = KV.match(line)
            if m:
                cur["kv"][m.group(1).strip()] = m.group(2).strip().strip('"')
    return secs

SND_KEY = re.compile(r"^(snd_|.*_sound$|.*_snd$)")
VISUAL_KEYS = {"visual", "item_visual", "hud_visual", "actor_visual", "player_hud_model"}
FILE_VAL = re.compile(r"^[\w\-. \\/]+\.(ogf|omf|dds|ogg|wav)$", re.I)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update-lock", action="store_true")
    ap.add_argument("--accept-removed", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--repo")
    ap.add_argument("--make-known", metavar="FILE", help="write all currently missing refs to FILE (baseline from a commit that is known to boot)")
    a = ap.parse_args()

    core = walk(CORE_GD)
    addon = walk(ADDON_GD)
    base = {norm(x) for x in readlines(BASEF)}
    known = {norm(x) for x in readlines(KNOWN)}
    base_secs = set(readlines(BASES))
    # particle names: the addon's own particles.xr (if any) wins over the base list
    pnames = {l[2:].strip().lower() for l in readlines(BASEP)}
    if os.path.isfile(os.path.join(ADDON_GD, "particles.xr")):
        import subprocess
        out = subprocess.run([sys.executable, "-I", os.path.join(HERE, "particles_merge.py"), "--list", os.path.join(ADDON_GD, "particles.xr")], capture_output=True, text=True).stdout
        pnames = {l[2:].strip().lower() for l in out.splitlines() if l[:2] in ("E ", "G ")}

    def exists(rel):
        rel = norm(rel)
        return rel in addon or rel in core or rel in base

    # textures named inside the addon's particles.xr: every sprite chunk stores two zero-terminated strings in a row,
    # the shader ("particles\\blend", "particles\\alpha_add" ...) and then the texture. A missing texture is only
    # "Can't find texture" in the log at level load, so it is easy to overlook.
    pxr = os.path.join(ADDON_GD, "particles.xr")
    particle_tex = set()
    if os.path.isfile(pxr):
        import re
        for m in re.finditer(rb"particles\\[A-Za-z0-9_]+\x00([\x20-\x7e]+)\x00", open(pxr, "rb").read()):
            for t in norm(m.group(1).decode("latin1")).split(","):      # distortion sprites carry two textures: "a,b"
                t = re.sub(r"\.(tga|bmp)$", "", t)       # the engine strips the extension of the stored name
                if len(t) >= 4:                         # ("#" is an editor placeholder)
                    particle_tex.add(t)

    refs = {}   # (kind, target) -> set(sources)
    def add(kind, target, src):
        refs.setdefault((kind, norm(target)), set()).add(src)

    # sections of the whole overlay (for hud / parents)
    all_secs = {}
    for rel, full in list(core.items()) + list(addon.items()):
        if rel.startswith("configs/") and rel.endswith(".ltx"):
            for s in parse_ltx(full):
                all_secs.setdefault(s["name"], s)

    for t in sorted(particle_tex):
        add("particle-texture", "textures/" + t + ".dds", "addon:particles.xr")

    for rel, full in addon.items():
        src = "addon:" + rel
        if rel.endswith(".ltx") and rel.startswith("configs/"):
            for s in parse_ltx(full):
                for k, v in s["kv"].items():
                    kl = k.lower()
                    if kl in VISUAL_KEYS and v:
                        t = v if v.lower().endswith(".ogf") else v + ".ogf"
                        add("model", "meshes/" + t, src + ":" + s["name"])
                    elif kl == "hud" and v and "weapon" in rel.replace("\\", "/") or kl == "hud" and re.match(r"^\w+$", v or ""):
                        if v and v not in all_secs and v not in base_secs:
                            add("hud-section", v, src + ":" + s["name"])
                    elif "particles" in kl and v and pnames and "\\" in v:
                        for nm in re.split(r"[,\s]+", v):
                            if nm and nm.lower() not in pnames:
                                add("particle", nm, src + ":" + s["name"] + " " + k)
                    elif SND_KEY.match(kl) and v:
                        # "path, volume, ..." ; only plain paths with a backslash are files
                        p = v.split(",")[0].strip()
                        if "\\" in p or "/" in p:
                            add("sound", "sounds/" + p + ".ogg", src + ":" + s["name"])
                    elif FILE_VAL.match(v):
                        pass  # ambiguous base dir, covered by ogf/omf checks below
                if s["kv"].get("class", "").upper().startswith("WP_"):
                    seen, stack, ok = set(), list(s["parents"]), False
                    while stack:
                        n = stack.pop()
                        if n in seen:
                            continue
                        seen.add(n)
                        if n.endswith("_immunities") or "immunities_sect" in all_secs.get(n, {}).get("kv", {}):
                            ok = True
                            break
                        stack.extend(all_secs.get(n, {}).get("parents", []))
                    if not ok and "immunities_sect" not in s["kv"]:
                        add("immunities", s["name"], src + ":" + s["name"])
                for p in s["parents"]:
                    if p not in all_secs:
                        add("parent", p, src + ":" + s["name"])
        elif rel.endswith(".ogf"):
            tex, omf = ogf_refs(full)
            for t in tex:
                if not t.strip():
                    continue
                t = t.replace("\\", "/")
                add("texture", "textures/" + t + ".dds", src)
            for o in omf:
                o = o.replace("\\", "/")
                add("omf", "meshes/" + o + ".omf", src)
        elif rel.endswith(".script"):
            txt = open(full, encoding="cp1251", errors="replace").read()
            for m in re.finditer(r'"([\w\-. \\/]+)\.(ogf|ogg|dds|omf)"', txt):
                p, ext = m.group(1), m.group(2).lower()
                base_dir = {"ogf": "meshes", "omf": "meshes", "ogg": "sounds", "dds": "textures"}[ext]
                add("script-" + ext, "%s/%s.%s" % (base_dir, p, ext), src)
        elif rel.endswith(".xml") and rel.startswith("configs/ui/"):
            txt = open(full, encoding="cp1251", errors="replace").read()
            for m in re.finditer(r'<(?:texture|file_name)>\s*([\w\-./\\]+)\s*</', txt) :
                n = m.group(1).replace("\\", "/")
                if exists("textures/" + n + ".dds") or "/" in n:
                    add("xml-texture", "textures/" + n + ".dds", src)
                else:
                    add("xml-texture", "textures/ui/" + n + ".dds", src)
            for m in re.finditer(r'<file\s+name="([\w\-./\\]+)"', txt):
                add("xml-texture", "textures/" + m.group(1) + ".dds", src)

    missing = []
    for (kind, target), srcs in sorted(refs.items()):
        if kind == "hud-section":
            continue
        if kind == "immunities":
            missing.append((kind, target, srcs))
            continue
        if kind == "particle":
            if target in known:
                continue
            missing.append((kind, target, srcs))
            continue
        if kind == "parent":
            if target in all_secs or target in base_secs:
                continue
            missing.append((kind, target, srcs))
            continue
        if exists(target):
            continue
        t = target
        if t in known:
            continue
        missing.append((kind, target, srcs))

    # hud sections must exist (item_visual inside is checked by the generic visual rule)
    for (kind, target), srcs in sorted(refs.items()):
        if kind == "hud-section":
            missing.append((kind, target, srcs))

    if a.make_known:
        with open(a.make_known, "w", encoding="utf8", newline="\n") as f:
            f.write("# refs that were missing from the repo at a commit that booted fine = files of the BASE game.\n")
            for kind, target, srcs in missing:
                f.write(target + "\n")
        print("known baseline written: %d" % len(missing))
        return
    # mandatory engine keys (tools/engine_weapon_keys.json, from xray-16) of the pack weapons, compared with a weapon of the same class
    # that is known to work: a key the peer has but the new weapon lacks would be "Can't find variable <key> in [wpn_x]"
    ek = os.path.join(HERE, "engine_weapon_keys.json")
    if os.path.isfile(ek):
        import json
        sys.path.insert(0, HERE)
        import weapon_fill as wf
        eng = json.load(open(ek, encoding="utf8"))["class"]
        WS = {}
        for f in sorted(os.listdir(wf.W)):
            if f.endswith(".ltx"):
                for k, v in wf.parse(os.path.join(wf.W, f)).items():
                    WS.setdefault(k, v)
        peers = {"WP_AK74": "wpn_ak74", "WP_SHOTG": "wpn_spas12"}
        for n, sec in wf.parse(wf.TARGET).items():
            c = sec["kv"].get("class")
            if c in peers and c in eng:
                mine, ref = wf.resolve(WS, n), wf.resolve(WS, peers[c])
                for k in eng[c]:
                    if k in ref and k not in mine:
                        missing.append(("engine-key", "%s: %s" % (n, k), {"addon:configs/weapons/fp_weapons_ermak.ltx:" + n}))
        if any(m[0] == "engine-key" for m in missing):
            rc = 1
    # lost files
    lock = {norm(x) for x in readlines(LOCK)}
    now = set(addon.keys())
    lost = sorted(lock - now)
    new = sorted(now - lock)

    rc = 0
    if missing:
        rc = 1
        print("MISSING references (%d):" % len(missing))
        by = {}
        for kind, target, srcs in missing:
            by.setdefault(kind, []).append((target, srcs))
        for kind, items in by.items():
            print("\n[%s] %d" % (kind, len(items)))
            for target, srcs in items[:80]:
                print("  %s\n      <- %s%s" % (target, sorted(srcs)[0], "  (+%d more)" % (len(srcs) - 1) if len(srcs) > 1 else ""))
            if len(items) > 80:
                print("  ... %d more" % (len(items) - 80))
    else:
        print("references: ok (%d checked)" % len(refs))
    if lost:
        rc = 1
        print("\nLOST addon files (in lock, not in tree) (%d):" % len(lost))
        for x in lost[:60]:
            print("  " + x)
    else:
        print("lock: no addon file lost (%d tracked)" % len(lock))
    if new:
        print("new addon files since lock: %d%s" % (len(new), "" if a.update_lock else "  (run --update-lock after review)"))

    if a.update_lock:
        keep = now if a.accept_removed else (now | lock)
        if lost and not a.accept_removed:
            print("lock kept entries of lost files (use --accept-removed if intentional)")
        open(LOCK, "w", encoding="utf8", newline="\n").write("# files accepted into the addon; see check_assets.py\n" + "\n".join(sorted(keep)) + "\n")
        print("lock updated: %d entries" % len(keep))
    sys.exit(rc)

if __name__ == "__main__":
    main()
