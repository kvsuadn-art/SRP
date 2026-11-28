#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Engine-order check of ltx inheritance: a parent section must be defined BEFORE its child in include order
(CInifile fails with "Can't open section 'x'" otherwise).
usage: python3 -I check_ltx_order.py --core <srp/gamedata/configs> --addon <addon/gamedata/configs> [--root system.ltx]
Overlays the addon over core (same relative path wins), follows #include from the root, reports violations.
Parents never defined anywhere in the repo are treated as base-game sections and listed separately."""
import argparse, os, re, sys

CP = "cp1251"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", required=True); ap.add_argument("--addon", required=True); ap.add_argument("--root", default="system.ltx")
    a = ap.parse_args()

    def path(rel):
        for base in (a.addon, a.core):
            p = os.path.join(base, rel.replace("\\", "/"))
            if os.path.isfile(p):
                return p
        return None

    order, owner = [], {}   # (section, parents, file)
    seen_files = []

    def walk(rel, cur_dir):
        full = os.path.normpath(os.path.join(cur_dir, rel.replace("\\", "/")))
        p = path(full)
        if not p:
            return
        for ln in open(p, encoding=CP, errors="replace"):
            ln = ln.split(";")[0].strip()
            m = re.match(r'#include\s+"([^"]+)"', ln)
            if m:
                walk(m.group(1), os.path.dirname(full)); continue
            m = re.match(r"^\[([^\]]+)\]\s*(?::\s*(.+))?", ln)
            if m:
                order.append((m.group(1), [x.strip() for x in (m.group(2) or "").split(",") if x.strip()], full))

    walk(a.root, "")
    defined, bad, base = set(), [], set()
    allnames = {n for n, _, _ in order}
    for n, parents, f in order:
        for p in parents:
            if p not in defined:
                (bad if p in allnames else base).append if False else None
                if p in allnames:
                    bad.append((n, p, f))
                else:
                    base.add(p)
        defined.add(n)
    print("sections in include order: %d" % len(order))
    print("parents defined only in base game (not in repo): %s" % sorted(base))
    print("ORDER VIOLATIONS: %d" % len(bad))
    for n, p, f in bad[:30]:
        print("  [%s] inherits %s which is defined later; file %s" % (n, p, f))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
