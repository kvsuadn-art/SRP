#!/usr/bin/env python3
# Freeplay extras: which config keys the ENGINE reads without a default (pSettings->r_xxx(section, "key") – a missing key is a fatal
# "Can't find variable <key> in [<section>]"), per weapon class. Source: OpenXRay/xray-16 (Shadow of Chernobyl / Call of Pripyat
# engine, public). ASSUMPTION: the engine of this game (SRP, built from "priquel" sources, closed) reads the same mandatory keys plus
# a few Clear Sky ones that xray-16 does not know (discovery_dependency, hit_probability_gd_* ...). So the result is a LOWER bound.
#   git clone --depth 1 https://github.com/OpenXRay/xray-16.git
#   python3 -I tools/engine_keys.py --src xray-16/src/xrGame --out tools/engine_weapon_keys.json
# Output: {"class": {"WP_AK74": [..keys..]}, "files": {"Weapon.cpp": [..]}}; the class -> source files map is CLASS_FILES below.
# Adaptation for SRP Freeplay: Eon
import argparse, json, os, re

CLASS_BASE = ["InventoryItem.cpp", "InventoryItemObject.cpp", "Weapon.cpp", "WeaponFire.cpp", "ShootingObject.cpp", "WeaponMagazined.cpp", "WeaponDispersion.cpp"]
CLASS_FILES = {
    "WP_AK74":  CLASS_BASE + ["WeaponAK74.cpp", "WeaponMagazinedWGrenade.cpp"],
    "WP_LR300": CLASS_BASE + ["WeaponLR300.cpp"],
    "WP_SHOTG": CLASS_BASE + ["WeaponShotgun.cpp"],
    "WP_BM16":  CLASS_BASE + ["WeaponShotgun.cpp", "WeaponBM16.cpp"],
    "WP_SVD":   CLASS_BASE + ["WeaponSVD.cpp"],
    "WP_PM":    CLASS_BASE + ["WeaponPistol.cpp", "WeaponPM.cpp"],
}
CALL = re.compile(r'pSettings->r_(?:float|u32|s32|u8|s8|u16|s16|bool|string|fvector2|fvector3|fvector4|fcolor|ivector|clsid)\s*\(\s*([\w\.\>\-\(\)\*]+)\s*,\s*"([^"]+)"\s*\)')

def mandatory(path):
    res = set()
    if not os.path.isfile(path):
        return res
    txt = open(path, encoding="utf8", errors="replace").read()
    for m in CALL.finditer(txt):
        # skip when the call is the 2nd argument of READ_IF_EXISTS(...): the pattern pSettings->r_ cannot be inside it, but
        # "pSettings->line_exist(sect, key) ? pSettings->r_xxx(...)" is guarded; check the preceding 80 chars
        before = txt[max(0, m.start() - 90):m.start()]
        if "line_exist" in before or "READ_IF_EXISTS" in before:
            continue
        res.add(m.group(2))
    return res

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    files = {}
    for f in {x for l in CLASS_FILES.values() for x in l}:
        files[f] = sorted(mandatory(os.path.join(a.src, f)))
    classes = {c: sorted({k for f in l for k in files[f]}) for c, l in CLASS_FILES.items()}
    json.dump({"note": "lower bound from OpenXRay/xray-16, see engine_keys.py", "class": classes, "files": files}, open(a.out, "w", encoding="utf8"), indent=1, ensure_ascii=False)
    for c, k in classes.items():
        print(c, len(k))
