#!/usr/bin/env python3
# Freeplay extras: which weapons the NPCs of every level carry (to place the skill books of fp_skills by level).
# Model: squads of misc\squad_descr_<level>.ltx -> npc sections -> character profiles (random one of
# <profile>_default_N for the sim_default_* sections, the exact one for named NPCs) -> weapons of the [spawn] supplies
# of gameplay\character_desc_*.xml. Weight of a weapon on a level = sum over its NPC of 1/(number of profiles in the family).
# Static NPCs of all.spawn are not counted (few). Source: the original game configs (CSOGSM/original), SRP changes no profile weapons.
# Usage: python3 -I tools/weapon_levels.py [--orig DIR] [--csv FILE]
import os, re, sys, argparse, collections

ORIG = "/home/claude/kvsuadn-art/csogsm/original/configs"
LEVELS = {"escape": ["escape"], "garbage": ["garbage"], "darkvalley": ["dark_valley"], "agroprom": ["agroprom", "agroprom_underground"],
          "marsh": ["marsh"], "military": ["military"], "red_forest": ["redforest"], "yantar": ["yantar"], "limansk": ["limansk"]}


def rd(p):
    return open(p, encoding="latin1").read()


def profiles(orig):
    """profile id -> {weapon: weight}"""
    res = {}
    d = os.path.join(orig, "gameplay")
    for f in sorted(os.listdir(d)):
        if not f.startswith("character_desc_") or not f.endswith(".xml"):
            continue
        txt = rd(os.path.join(d, f))
        for m in re.finditer(r'<specific_character\s+id\s*=\s*"([^"]+)"(.*?)</specific_character>', txt, re.S):
            sup = re.search(r"<supplies>(.*?)</supplies>", m.group(2), re.S)
            w = collections.Counter()
            if sup:
                for line in sup.group(1).split("\\n"):
                    line = line.strip()
                    mm = re.match(r"^(wpn_[a-z0-9_\-]+)\s*(?:=\s*(\d+))?\s*(?:,\s*prob\s*=\s*([0-9.]+))?", line)
                    if mm and not re.search(r"binoc|knife|addon|_sil|scope", mm.group(1)):
                        w[mm.group(1)] += float(mm.group(3) or 1)
            res[m.group(1)] = w
    return res


def npc_weapons(name, prof):
    """weapon weights of one npc section name of a squad"""
    if name in prof:
        return prof[name]
    fam = [k for k in prof if re.match("^" + re.escape(name) + r"_default_\d+$", k)]
    if not fam:
        return None
    tot = collections.Counter()
    for k in fam:
        for w, v in prof[k].items():
            tot[w] += v / len(fam)
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", default=ORIG)
    ap.add_argument("--csv")
    a = ap.parse_args()
    prof = profiles(a.orig)
    per = {l: collections.Counter() for l in LEVELS}
    npcs = {l: 0 for l in LEVELS}
    unknown = collections.Counter()
    for lvl, files in LEVELS.items():
        for f in files:
            p = os.path.join(a.orig, "misc", "squad_descr_%s.ltx" % f)
            if not os.path.exists(p):
                continue
            for line in rd(p).splitlines():
                m = re.match(r"^\s*npc\s*=\s*(.*?)\s*(?:;.*)?$", line)
                if not m:
                    continue
                for n in [x.strip() for x in m.group(1).split(",") if x.strip()]:
                    w = npc_weapons(n, prof)
                    npcs[lvl] += 1
                    if w is None:
                        unknown[n] += 1
                        continue
                    per[lvl].update(w)
    books = []
    skills = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gamedata", "configs", "misc", "fp_skills.ltx")
    for line in rd(skills).splitlines():
        m = re.match(r"^(skill_book_\S+)\s*=\s*(wpn_\S+)", line)
        if m:
            books.append((m.group(1), m.group(2)))
    print("npc per level:", dict(npcs))
    print("%-24s %s" % ("book (weapon)", " ".join("%6s" % l[:6] for l in LEVELS)))
    rows = []
    for b, w in books:
        vals = [per[l][w] for l in LEVELS]
        tot = sum(vals)
        rows.append((b, w, vals, tot))
        pct = ["%5.0f%%" % (100 * v / tot) if tot else "     -" for v in vals]
        print("%-24s %s   (%.1f)" % (b[11:], " ".join(pct), tot))
    if unknown:
        print("npc sections without profile (not counted): %d kinds, e.g. %s" % (len(unknown), ", ".join(n for n, _ in unknown.most_common(8))))
    if a.csv:
        import csv
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as f:
            c = csv.writer(f, delimiter=";")
            c.writerow(["book", "weapon"] + list(LEVELS) + ["total"])
            for b, w, vals, tot in rows:
                c.writerow([b, w] + ["%.2f" % v for v in vals] + ["%.2f" % tot])


if __name__ == "__main__":
    main()
