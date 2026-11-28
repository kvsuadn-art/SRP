#!/usr/bin/env python3
# Freeplay extras: completes the keys of the weapons ported from Ermak.Redemption (fp_weapons_ermak.ltx).
# Redemption weapons rely on ITS default_weapon_params / weapon_probability / identity_immunities (defines.ltx); here those parent
# sections are the ones of the base game, which do not define the same keys -> the engine stops with
# "Can't find variable hit_impulse in [wpn_aek971]" (fatal, b38 log). Own keys always win over parents, so the missing keys are
# written into the section itself:
#   1. keys of the three Redemption parents (values of the pack), 2. keys that >= 80 % of the weapons of the same class in
#   configs/weapons/w_*.ltx define but the new weapon does not have, with the values of one peer weapon (PEER below).
# Lines written by this tool end with "; fp_fill" and are replaced on every run (idempotent).
# Usage: python3 -I tools/weapon_fill.py --redemption <Ermak.Redemption/configs>   (called by weapon_port.py at the end)
# Adaptation for SRP Freeplay: Eon
import argparse, collections, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, "gamedata", "configs", "weapons")
TARGET = os.path.join(W, "fp_weapons_ermak.ltx")
PEER = {"WP_SHOTG": "wpn_bm16", "WP_AK74": "wpn_ak74"}
REDEMPTION_PARENTS = ("identity_immunities", "weapon_probability", "default_weapon_params")
SKIP = {"immunities_sect", "slot", "description", "grenade_launcher_name", "grenade_launcher_x", "grenade_launcher_y"}   # base-game parent provides / the weapon sets its own
MARK = "; fp_fill"

def parse(path):
    out, cur = {}, None
    for l in open(path, encoding="cp1251", errors="replace"):
        l = l.split(";")[0]
        m = re.match(r"\s*\[([^\]]+)\]\s*(?::\s*(.*))?", l)
        if m:
            cur = out.setdefault(m.group(1).strip(), {"p": [x.strip() for x in (m.group(2) or "").split(",") if x.strip()], "kv": {}})
            continue
        m = re.match(r"\s*([^=\s][^=]*?)\s*=\s*(.*?)\s*$", l)
        if m and cur is not None:
            cur["kv"][m.group(1)] = m.group(2)
    return out

def resolve(S, n, seen=None):
    seen = seen if seen is not None else set()
    if n in seen or n not in S:
        return {}
    seen.add(n)
    d = {}
    for p in reversed(S[n]["p"]):
        d.update(resolve(S, p, seen))
    d.update(S[n]["kv"])
    return d

def run(redemption):
    S = {}
    for f in sorted(os.listdir(W)):
        if f.endswith(".ltx") and not f.startswith("fp_"):
            for k, v in parse(os.path.join(W, f)).items():
                S.setdefault(k, v)
    for k, v in parse(os.path.join(W, "fp_wpn_sounds.ltx")).items():
        S.setdefault(k, v)
    R = parse(os.path.join(redemption, "defines.ltx"))
    pack_keys = collections.OrderedDict()
    for p in REDEMPTION_PARENTS:
        for k, v in R.get(p, {"kv": {}})["kv"].items():
            if k not in SKIP:
                pack_keys[k] = v
    text = open(TARGET, "rb").read().decode("cp1251")
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = [l for l in text.split(eol) if not l.rstrip().endswith(MARK)]
    text = eol.join(lines)
    T = parse(TARGET) if False else None
    # parse the cleaned text
    tmp = TARGET + ".tmp"
    open(tmp, "wb").write(text.encode("cp1251"))
    NT = parse(tmp); os.remove(tmp)
    allS = dict(S); allS.update(NT)
    by_class = collections.defaultdict(list)
    for n, sec in S.items():
        r = resolve(S, n)
        if r.get("class", "").startswith("WP_"):
            by_class[r["class"]].append(r)
    out_text = text
    report = []
    for n, sec in NT.items():
        cls = sec["kv"].get("class")
        if not cls or not cls.startswith("WP_") or cls not in PEER:
            continue
        own = resolve(allS, n)
        add = collections.OrderedDict()
        for k, v in pack_keys.items():
            if k not in own:
                add[k] = (v, "pack")
        peers = by_class[cls]
        cnt = collections.Counter(k for r in peers for k in r)
        peer = resolve(S, PEER[cls])
        for k, c in cnt.items():
            if c >= 0.8 * len(peers) and k not in own and k not in add and k in peer and k not in SKIP:
                add[k] = (peer[k], PEER[cls])
        if not add:
            continue
        block = eol.join("%s = %s %s %s" % (k, v, MARK, src) for k, (v, src) in add.items())
        out_text = re.sub(r"(?m)^(\[%s\][^\r\n]*)(\r?\n)" % re.escape(n), lambda m: m.group(1) + m.group(2) + block + m.group(2), out_text, count=1)
        report.append((n, list(add)))
    open(TARGET, "wb").write(out_text.encode("cp1251"))
    for n, ks in report:
        print("%s: +%d keys: %s" % (n, len(ks), ", ".join(ks)))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--redemption", required=True)
    run(ap.parse_args().redemption)
