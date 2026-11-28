#!/usr/bin/env python3
"""Optional Features drift check.

Every file of an optional feature is a FULL copy of a file of the game, so it silently overwrites any later change of that file.
This tool remembers, for each feature file, which version of the target file it was built against (sha1 of the target) and reports
the feature files whose target has changed since then: those must be merged again (git merge-file: base = the target as it was,
ours = the target now, theirs = the feature file).

  python3 -I tools/check_optional.py            check (exit 1 on drift)
  python3 -I tools/check_optional.py --update   accept the current state (after re-merging)

Two trees:
  <repo>/Optional Features/<group>/<feature>/gamedata/...   features of SRP, targets are <repo>/gamedata/...
The addon is compatible with the core only, not with the optional features: they are not checked against the addon files.
"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(ADDON))
MANIFEST = os.path.join(HERE, "optional_manifest.json")


def sha(path):
    b = open(path, "rb").read().replace(b"\r\n", b"\n")
    return hashlib.sha1(b).hexdigest()


def collect():
    res = {}
    trees = [
        (os.path.join(REPO, "Optional Features"), os.path.join(REPO, "gamedata"), "core"),
    ]
    for tree, target_root, tag in trees:
        for root, _, files in os.walk(tree):
            for f in files:
                p = os.path.join(root, f)
                parts = os.path.relpath(p, tree).replace(os.sep, "/").split("/")
                if "gamedata" not in parts:
                    continue
                i = parts.index("gamedata")
                rel = "/".join(parts[i + 1:])
                tgt = os.path.join(target_root, rel)
                key = tag + ":" + "/".join(parts)
                res[key] = {"target": rel, "sha": sha(tgt) if os.path.exists(tgt) else None}
    return res


def main():
    cur = collect()
    if "--update" in sys.argv:
        json.dump(cur, open(MANIFEST, "w"), indent=0, sort_keys=True)
        print("manifest updated: %d feature files" % len(cur))
        return 0
    old = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {}
    bad = 0
    for k, v in sorted(cur.items()):
        o = old.get(k)
        if o is None:
            print("NEW      ", k)
        elif o["sha"] != v["sha"]:
            print("DRIFT    ", k, "(target %s changed)" % v["target"])
            bad += 1
    for k in old:
        if k not in cur:
            print("REMOVED  ", k)
    print("%d feature files, %d drifted" % (len(cur), bad))
    return 1 if bad else 0


sys.exit(main())
