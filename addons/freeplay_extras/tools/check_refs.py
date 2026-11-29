#!/usr/bin/env python3
# Freeplay extras: logical reference check (complements check_assets.py, which checks files/models/textures/sounds).
# Finds BEFORE the game starts the crashes of the kind "XML node not found" / "Can't open section" / "function not found":
#   scope   scope_texture = X           -> node <X> in ui\scopes.xml and ui\scopes_16.xml
#   section scope_name/silencer_name/grenade_launcher_name/ammo_class/grenade_class/hud/parents -> section exists
#   dialog  precondition/action mod.func -> function exists in scripts\mod.script; actor_dialog/start_dialog -> dialog id exists;
#           has_info/dont_has_info/give_info/disable_info -> info_portion exists; <text> -> string id exists (eng and rus)
#   ui      <texture>X</texture> in ui xml -> id in some textures_descr
#   logic   %=func / {=func / {!func in configs\scripts ltx -> function in xr_effects / xr_conditions
# Overlay: original game (CSOGSM/original) < core gamedata < addon gamedata (a file with the same relative path replaces the lower one).
# Only references coming from ADDON files are reported; --core also reports refs from core files.
# Usage: python3 -I tools/check_refs.py [--core] [--original DIR]   exit 1 if something is missing
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(ADDON))
ORIG = "/home/claude/kvsuadn-art/csogsm/original"
if "--original" in sys.argv:
    ORIG = sys.argv[sys.argv.index("--original") + 1]
SHOW_CORE = "--core" in sys.argv

layers = [("orig", ORIG), ("core", os.path.join(REPO, "gamedata")), ("addon", os.path.join(ADDON, "gamedata"))]
files = {}                     # rel (lower, '/') -> (layer, abspath)
for layer, base in layers:
    for d, _, fs in os.walk(base):
        for f in fs:
            p = os.path.join(d, f)
            files[os.path.relpath(p, base).replace(os.sep, "/").lower()] = (layer, p)

def read(p):
    return open(p, encoding="latin1").read()

def under(prefix, ext):
    for rel, (layer, p) in files.items():
        if rel.startswith(prefix) and rel.endswith(ext):
            yield rel, layer, p

HEAD = re.compile(r"^\s*\[([^\]]+)\]\s*(?::\s*([^;]*))?")
KV = re.compile(r"^\s*([^=\s;]+)\s*=\s*([^;]*)")
sections = set()
refs = []                      # (rel, layer, line, kind, value, context)
REFKEYS = {"scope_name", "silencer_name", "grenade_launcher_name", "ammo_class", "grenade_class", "hud"}
for rel, layer, p in under("configs/", ".ltx"):
    cur = None
    for n, line in enumerate(read(p).splitlines(), 1):
        m = HEAD.match(line)
        if m:
            cur = m.group(1).strip()
            sections.add(cur)
            for par in [x.strip() for x in (m.group(2) or "").split(",") if x.strip()]:
                refs.append((rel, layer, n, "section", par, "parent of [%s]" % cur))
            continue
        m = KV.match(line)
        if m and cur:
            k, v = m.group(1), m.group(2).strip()
            if k in REFKEYS and v:
                for item in [x.strip() for x in v.split(",") if x.strip()]:
                    refs.append((rel, layer, n, "section", item, "%s of [%s]" % (k, cur)))
            elif k == "scope_texture" and v:
                refs.append((rel, layer, n, "scope", v, "[%s]" % cur))

def nodes(rel):
    e = files.get(rel)
    return set(re.findall(r"<(\w+)[\s>]", read(e[1]))) if e else set()
scope_nodes = nodes("configs/ui/scopes.xml") & nodes("configs/ui/scopes_16.xml")

# scripts: functions per module
funcs = {}
FDEF = re.compile(r"^\s*function\s+(?:[\w.]+[.:])?(\w+)|^\s*(\w+)\s*=\s*function", re.M)
for rel, layer, p in under("scripts/", ".script"):
    mod = os.path.basename(rel)[:-7]
    funcs[mod] = {m.group(1) or m.group(2) for m in FDEF.finditer(read(p))}

# info portions, dialogs, strings, texture ids
infos, dialogs, strings, tex_ids = set(), set(), set(), set()
for rel, layer, p in under("configs/gameplay/", ".xml"):
    t = read(p)
    infos |= set(re.findall(r'<info_portion\s+id\s*=\s*"([^"]+)"', t))
    dialogs |= set(re.findall(r'<dialog\s+id\s*=\s*"([^"]+)"', t))
for rel, layer, p in under("configs/text/", ".xml"):
    lang = rel.split("/")[2]
    for i in re.findall(r'<string\s+id\s*=\s*"([^"]+)"', read(p)):
        strings.add((lang, i))
for rel, layer, p in under("configs/ui/textures_descr/", ".xml"):
    tex_ids |= set(re.findall(r'<texture\s+id\s*=\s*"([^"]+)"', read(p)))
LANGS = ("eng", "rus")        # a string absent in one of them shows its raw id in that language (not a crash)

# dialogs / character_desc / ui xml refs
FN = re.compile(r"^\w+\.\w+$")
TAGS = (("precondition", "func"), ("action", "func"), ("has_info", "info"), ("dont_has_info", "info"),
        ("give_info", "info"), ("disable_info", "info"), ("actor_dialog", "dialog"), ("start_dialog", "dialog"),
        ("text", "string"))
for rel, layer, p in under("configs/gameplay/", ".xml"):
    for n, line in enumerate(read(p).splitlines(), 1):
        if "<!--" in line:
            continue
        for tag, kind in TAGS:
            for v in re.findall(r"<%s>\s*([^<\s][^<]*?)\s*</%s>" % (tag, tag), line):
                if kind == "func":
                    if FN.match(v):
                        refs.append((rel, layer, n, "func", v, tag))
                elif kind == "string":
                    if re.match(r"^[A-Za-z_]\w*$", v):
                        refs.append((rel, layer, n, "string", v, tag))
                else:
                    refs.append((rel, layer, n, kind, v, tag))
for rel, layer, p in under("configs/ui/", ".xml"):
    if "textures_descr/" in rel:
        continue
    for n, line in enumerate(read(p).splitlines(), 1):
        for v in re.findall(r"<texture[^>]*>\s*([^<\s]+)\s*</texture>", line):
            if "\\" not in v and "/" not in v:
                refs.append((rel, layer, n, "texid", v, "<texture>"))

# logic effects / conditions
effects, conds = funcs.get("xr_effects", set()), funcs.get("xr_conditions", set())
for rel, layer, p in under("configs/scripts/", ".ltx"):
    for n, line in enumerate(read(p).split("\n"), 1):
        line = line.split(";", 1)[0]
        for blk in re.findall(r"%([^%]*)%", line):
            for f in re.findall(r"=\s*(\w+)", blk):
                refs.append((rel, layer, n, "effect", f, "%...%"))
        for blk in re.findall(r"\{([^}]*)\}", line):
            for f in re.findall(r"[=!]\s*(\w+)", blk):
                refs.append((rel, layer, n, "cond", f, "{...}"))

def ok(kind, v):
    if kind == "scope":
        return v in scope_nodes
    if kind == "section":
        return v in sections
    if kind == "func":
        mod, fn = v.split(".", 1)
        return fn in funcs.get(mod, ())
    if kind == "info":
        return v in infos
    if kind == "dialog":
        return v in dialogs
    if kind == "string":
        return all((l, v) in strings for l in LANGS)
    if kind == "texid":                 # the engine also composes <id>_e/_d/_t/_h state variants of a button texture
        return v in tex_ids or any(t.startswith(v + "_") for t in tex_ids)
    if kind == "effect":
        return v in effects
    if kind == "cond":
        return v in conds
    return True

bad = {}
orig_refs = {(k, v) for _, l, _, k, v, _ in refs if l == "orig"}
for rel, layer, n, kind, v, ctx in refs:
    if layer == "orig" or (layer == "core" and not SHOW_CORE):
        continue
    if layer == "core" and (kind, v) in orig_refs:     # dangling in the original game too: not ours
        continue
    if not ok(kind, v):
        bad.setdefault((kind, v), []).append("%s:%d %s [%s]" % (rel, n, ctx, layer))
for (kind, v), where in sorted(bad.items()):
    print("MISSING %-7s %-40s %s%s" % (kind, v, where[0], " (+%d more)" % (len(where) - 1) if len(where) > 1 else ""))
print("refs checked: %d, distinct missing: %d" % (len(refs), len(bad)))
sys.exit(1 if bad else 0)
