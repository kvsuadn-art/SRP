#!/usr/bin/env python3
# Freeplay extras: weapon HUD animation names (anm_*) must exist in some .omf of the game. Prevents the FATAL
# "motion not found [name]" (player_hud_motion_container::load) which happens when the weapon is taken into the hands.
# Universe of motion names: every .omf in core gamedata, addon gamedata, Optional Features (+ --omf DIR extra, e.g. original game meshes).
# A name is accepted if it exists in ANY of those omf (we do not model the engine's per-model omf lookup: that would give false alarms,
# so this finds only names that are certainly missing). Comma-separated alternatives ("a, b"): all of them must exist.
# Usage: python3 -I tools/check_anims.py [--omf DIR ...]   exit 1 if something is missing
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ADDON = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(ADDON))
dirs = [os.path.join(REPO, "gamedata"), os.path.join(ADDON, "gamedata"), os.path.join(REPO, "Optional Features")]
for i, a in enumerate(sys.argv):
    if a == "--omf": dirs.append(sys.argv[i + 1])
names = set()
for base in dirs:
    for d, _, fs in os.walk(base):
        for f in fs:
            if f.lower().endswith(".omf"):
                names |= {m.decode("latin1") for m in re.findall(rb"[A-Za-z0-9_]{3,64}", open(os.path.join(d, f), "rb").read())}
KEYS = ("anm_show", "anm_hide", "anm_idle", "anm_idle_sprint", "anm_idle_moving", "anm_shots", "anm_reload", "anm_idle_aim", "anm_bore", "anm_switch")
bad = {}
for base, tag in ((os.path.join(REPO, "gamedata"), "core"), (os.path.join(ADDON, "gamedata"), "addon")):
    for d, _, fs in os.walk(os.path.join(base, "configs")):
        for f in fs:
            if not f.endswith(".ltx"): continue
            cur = None
            for n, line in enumerate(open(os.path.join(d, f), encoding="latin1"), 1):
                line = line.split(";", 1)[0]
                m = re.match(r"\s*\[([^\]]+)\]", line)
                if m: cur = m.group(1); continue
                m = re.match(r"\s*(anm_\w+)\s*=\s*(.*)", line)
                if m and m.group(1).startswith(KEYS[0][:4]) and cur:
                    for v in [x.strip() for x in m.group(2).split(",") if x.strip()]:
                        if v not in names:
                            bad.setdefault((v,), []).append("%s:%d [%s] %s [%s]" % (os.path.relpath(os.path.join(d, f), REPO), n, cur, m.group(1), tag))
for (v,), w in sorted(bad.items()):
    print("MISSING anim %-34s %s%s" % (v, w[0], " (+%d)" % (len(w) - 1) if len(w) > 1 else ""))
print("distinct missing: %d" % len(bad)); sys.exit(1 if bad else 0)
