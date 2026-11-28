#!/usr/bin/env python3
# Freeplay extras: localization check for the spawn menu list.
# For every entry of gamedata/configs/spawn_list.ltx: resolves inv_name / inv_weight through the parent
# chain and checks that the name id exists in the rus / eng string tables.
# Layers (later wins): original game configs (CSOGSM/original/configs) < core gamedata < addon.
#
# Usage: python3 -I tools/loc_check.py [--original DIR] [--csv FILE]
import os, re, sys, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON_CFG = os.path.join(os.path.dirname(HERE), "gamedata", "configs")
CORE_CFG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "gamedata", "configs")
ORIG_CFG = "/home/claude/kvsuadn-art/csogsm/original/configs"

HEAD = re.compile(r"^\s*\[([^\]]+)\]\s*(?::\s*([^;]*))?")
KEY = re.compile(r"^\s*([^=\s;]+)\s*=\s*(.*?)\s*$")
STR = re.compile(r'<string\s+id\s*=\s*"([^"]+)"\s*>(.*?)</string>', re.S)
TXT = re.compile(r"<text[^>]*>(.*?)</text>", re.S)


def read_ltx(base, secs):
    for d, _, files in os.walk(base):
        for f in sorted(files):
            if not f.endswith(".ltx"):
                continue
            cur = None
            for line in open(os.path.join(d, f), encoding="latin1"):
                line = line.split(";", 1)[0]
                m = HEAD.match(line)
                if m:
                    name = m.group(1).strip()
                    parents = [p.strip() for p in (m.group(2) or "").split(",") if p.strip()]
                    cur = secs.setdefault(name, {"parents": [], "keys": {}})
                    if parents:
                        cur["parents"] = parents
                    continue
                k = KEY.match(line)
                if cur is not None and k:
                    cur["keys"][k.group(1)] = k.group(2)


def read_strings(lang, bases, skip=()):
    out = {}
    for base in bases:
        d = os.path.join(base, "text", lang)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".xml") and f not in skip:
                raw = open(os.path.join(d, f), "rb").read().decode("cp1251", "replace")
                for sid, body in STR.findall(raw):
                    m = TXT.search(body)
                    out[sid] = (m.group(1).strip() if m else "")
    return out


def resolve(secs, name, key, seen=()):
    s = secs.get(name)
    if s is None or name in seen:
        return None
    if key in s["keys"]:
        return s["keys"][key]
    for p in s["parents"]:
        v = resolve(secs, p, key, seen + (name,))
        if v is not None:
            return v
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", default=ORIG_CFG)
    ap.add_argument("--csv")
    a = ap.parse_args()
    layers = [a.original, CORE_CFG, ADDON_CFG]
    secs = {}
    for b in layers:
        read_ltx(b, secs)
    rus, eng = read_strings("rus", layers), read_strings("eng", layers)

    entries, grp = [], None
    for line in open(os.path.join(ADDON_CFG, "spawn_list.ltx"), encoding="latin1"):
        line = line.strip()
        if line.startswith("["):
            grp = line.strip("[]")
        elif line:
            entries.append((grp, line))

    rows, bad = [], {"no_section": [], "no_inv_name": [], "no_rus": [], "no_eng": [], "no_weight": []}
    for grp, n in entries:
        if n not in secs:
            bad["no_section"].append(n); rows.append((grp, n, "", "", "", "no_section")); continue
        nm = resolve(secs, n, "inv_name")
        ov = "fp_n_" + n                       # spawner-only override from fp_names.xml
        if ov in rus:
            rows.append((grp, n, ov, rus[ov], eng.get(ov, ""), "" if ov in eng else "no_eng"))
            if ov not in eng:
                bad["no_eng"].append(n)
            continue
        w = resolve(secs, n, "inv_weight")
        if w is None:
            bad["no_weight"].append(n)
        if not nm:
            bad["no_inv_name"].append(n); rows.append((grp, n, "", "", "", "no_inv_name")); continue
        r, e = rus.get(nm), eng.get(nm)
        if not r:
            bad["no_rus"].append(n)
        if not e:
            bad["no_eng"].append(n)
        rows.append((grp, n, nm, r or "", e or "", ""))

    print("spawn_list entries:", len(entries))
    for k, v in bad.items():
        print("%-12s %d" % (k, len(v)))
    for k in ("no_section", "no_inv_name", "no_rus", "no_weight"):
        for n in bad[k]:
            print("  %s: %s" % (k, n))
    if a.csv:
        import csv
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["group", "section", "inv_name", "rus", "eng", "problem"])
            w.writerows(rows)
    return 1 if (bad["no_rus"] or bad["no_inv_name"] or bad["no_section"]) else 0


if __name__ == "__main__":
    sys.exit(main())
