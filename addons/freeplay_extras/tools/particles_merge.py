#!/usr/bin/env python3
# Freeplay extras: particles.xr tool. The weapon pack (Last Raid) refers to particle effects (shell_particles = weapons\556x45,
# amik\weapons\nato_shoot_00 ...) that are not in the particles.xr of the base game -> "Particle effect or group doesn't exist" (fatal).
# The file is a plain chunk file: chunk 1 = version, chunk 3 = effects (sub-chunk per effect, index = id), chunk 4 = groups.
# In every effect/group the inner chunk 2 is the zero-terminated name.
#
#   python3 particles_merge.py --list <particles.xr>                      # prints effect and group names ("E name" / "G name")
#   python3 particles_merge.py --base <base particles.xr> --extra <pack particles.xr> --out <out.xr>
#       result = base + every effect/group of the pack whose name is not in base (base entries are never replaced, so SRP and
#       base-game effects stay exactly as they are); sub-chunks are renumbered. Groups refer to effects by name, so nothing else changes.
# Adaptation for SRP Freeplay: Eon
import argparse, struct, sys

def chunks(b, o, e):
    out = []
    while o + 8 <= e:
        cid, size = struct.unpack_from("<II", b, o)
        if cid >> 31:
            sys.exit("compressed chunk at %d: not supported" % o)
        out.append((cid, o + 8, size))
        o += 8 + size
    return out

def load(path):
    b = open(path, "rb").read()
    top = chunks(b, 0, len(b))
    res = {"ver": None, 3: [], 4: []}
    for cid, o, s in top:
        if cid == 1:
            res["ver"] = b[o:o + s]
        elif cid in (3, 4):
            for sid, so, ss in chunks(b, o, o + s):
                name = None
                for iid, io, isz in chunks(b, so, so + ss):
                    if iid == 2:
                        name = b[io:io + isz].split(b"\0")[0].decode("latin1")
                        break
                res[cid].append((name, b[so:so + ss]))
    return res

def write(path, ver, effects, groups):
    def lst(items, cid):
        body = b"".join(struct.pack("<II", i, len(d)) + d for i, (_, d) in enumerate(items))
        return struct.pack("<II", cid, len(body)) + body
    open(path, "wb").write(struct.pack("<II", 1, len(ver)) + ver + lst(effects, 3) + lst(groups, 4))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list")
    ap.add_argument("--base"); ap.add_argument("--extra"); ap.add_argument("--out")
    a = ap.parse_args()
    if a.list:
        r = load(a.list)
        for n, _ in r[3]: print("E", n)
        for n, _ in r[4]: print("G", n)
        return
    base, extra = load(a.base), load(a.extra)
    eff = list(base[3]); grp = list(base[4])
    have = {n for n, _ in eff} | {n for n, _ in grp}
    add_e = [x for x in extra[3] if x[0] not in have]
    add_g = [x for x in extra[4] if x[0] not in have]
    write(a.out, base["ver"], eff + add_e, grp + add_g)
    print("effects %d + %d, groups %d + %d -> %s" % (len(eff), len(add_e), len(grp), len(add_g), a.out))

if __name__ == "__main__":
    main()
