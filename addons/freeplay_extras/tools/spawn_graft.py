#!/usr/bin/env python3
# Freeplay extras: replaces ONE object of an all.spawn with the same-named object of another all.spawn (raw chunk copy).
# No decompile/compile of the 49000 objects: only the chunk of the object and the sizes of its parent chunks change, every
# other byte stays as it is. The graph, way points and the other objects are not touched, so there is nothing to get wrong
# in a (de)compiler. Written for the Freeplay stash: SRP has the rucksack of the Clear Sky base as a decorative physic_object,
# OGSM Extended has it as an inventory_box of the level (stands on the table). Both files are Clear Sky all.spawn (version 124).
#
# all.spawn layout (X-Ray chunk file, a chunk = u32 id, u32 size, data; bit 31 of the id = compressed, not used here):
#   chunk 1 (alife) { chunk 0: u32 object count; chunk 1 { chunk <index>: one object }; chunk 2: unknown }
# An object chunk holds two sub-chunks: 0 = u16 index, 1 = spawn packet (12 bytes header, zstring section_name, zstring name, ...)
#
# Usage: python3 -I tools/spawn_graft.py --dest SRP/all.spawn --donor OGSM/all.spawn --name mar_physic_object_0039 --out new.spawn [--check]
import argparse, struct, sys


def chunks(data, pos=0, end=None):
    end = len(data) if end is None else end
    while pos < end:
        cid, size = struct.unpack_from("<II", data, pos)
        if cid & 0x80000000:
            raise SystemExit("compressed chunk at %d: not supported" % pos)
        yield cid, pos, size           # id, offset of the header, size of the data
        pos += 8 + size


def zstr(data, pos):
    e = data.index(b"\0", pos)
    return data[pos:e].decode("latin1"), e + 1


def find_alife(data):
    for cid, pos, size in chunks(data):
        if cid == 1:
            return pos, size
    raise SystemExit("no alife chunk")


def find_objects(data):
    apos, asize = find_alife(data)
    for cid, pos, size in chunks(data, apos + 8, apos + 8 + asize):
        if cid == 1:
            return apos, pos, size
    raise SystemExit("no objects chunk")


def chunks_size(data, pos):
    return struct.unpack_from("<I", data, pos + 4)[0]


def entity_info(data, pos):
    """(section, name) of the object chunk at pos (header offset)"""
    for cid, spos, ssize in chunks(data, pos + 8, pos + 8 + chunks_size(data, pos)):
        if cid == 1:
            break
    else:
        raise ValueError("no spawn sub-chunk")
    p = spos + 8 + 12             # 12 bytes of packet header (sizes, type) precede the section name
    section, p = zstr(data, p)
    name, p = zstr(data, p)
    return section, name


def find_object(data, name):
    apos, opos, osize = find_objects(data)
    hits = []
    for cid, pos, size in chunks(data, opos + 8, opos + 8 + osize):
        try:
            sec, nm = entity_info(data, pos)
        except Exception:
            continue
        if nm == name:
            hits.append((cid, pos, size, sec))
    return apos, opos, hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--donor", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true", help="only report what would be replaced")
    a = ap.parse_args()
    dest = open(a.dest, "rb").read()
    donor = open(a.donor, "rb").read()
    dapos, dopos, dh = find_object(dest, a.name)
    _, _, nh = find_object(donor, a.name)
    if len(dh) != 1 or len(nh) != 1:
        raise SystemExit("object %r: found %d in dest, %d in donor (need exactly 1 each)" % (a.name, len(dh), len(nh)))
    did, dpos, dsize, dsec = dh[0]
    nid, npos, nsize, nsec = nh[0]
    print("dest : index %d, section %s, %d bytes" % (did, dsec, dsize))
    print("donor: index %d, section %s, %d bytes" % (nid, nsec, nsize))
    if a.check:
        return
    new_data = donor[npos + 8: npos + 8 + nsize]
    delta = nsize - dsize
    out = bytearray(dest[:dpos])
    out += struct.pack("<II", did, nsize) + new_data       # keep the destination index
    out += dest[dpos + 8 + dsize:]
    # parent chunks: objects (opos) and alife (apos) grow by delta; they start before dpos so their offsets are unchanged
    for pos in (dopos, dapos):
        cid, size = struct.unpack_from("<II", out, pos)
        struct.pack_into("<II", out, pos, cid, size + delta)
    open(a.out, "wb").write(out)
    print("written %s (%+d bytes)" % (a.out, delta))


if __name__ == "__main__":
    main()
