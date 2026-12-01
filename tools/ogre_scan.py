import struct, sys, os
from collections import Counter

CHUNKS = {
    0x1000: "M_HEADER", 0x3000: "M_MESH", 0x4000: "M_SUBMESH",
    0x4100: "M_SUBMESH_NAME_TABLE", 0x4110: "NAME_TABLE_ELEMENT",
    0x4200: "M_EDGE_LISTS", 0x4210: "EDGE_LIST_LOD", 0x4211: "EDGE_GROUP",
    0x4300: "M_POSITIONS", 0x4400: "M_NORMALS",
    0x5000: "M_GEOMETRY", 0x5100: "VERTEX_DECLARATION", 0x5110: "VERTEX_ELEMENT",
    0x5200: "VERTEX_BUFFER", 0x5210: "VERTEX_BUFFER_DATA",
    0x5300: "INDEX_BUFFER",
    0x6000: "SKELETON_LINK", 0x7000: "BONE_ASSIGNMENT",
    0x8000: "LOD_LEVEL", 0x8100: "LOD_USAGE", 0x8110: "LOD_MANUAL",
    0x8120: "LOD_GENERATED", 0x9000: "MESH_BOUNDS",
    0xA000: "SUBMESH_OPERATION", 0xB000: "SUBMESH_BONE_ASSIGNMENT",
    0xC000: "EXTREME_POINT", 0xD000: "TEXTURE_ALIAS",
}

path = sys.argv[1]
buf = open(path, "rb").read()
n = len(buf)
print(f"=== {os.path.basename(path)}  {n} bytes ===")

hits = []
i = 0
while i + 6 <= n:
    cid = struct.unpack_from("<H", buf, i)[0]
    if cid in CHUNKS and cid != 0x1000:
        ln = struct.unpack_from("<I", buf, i + 2)[0]
        if 0 <= ln <= n - (i + 6):
            hits.append((i, cid, ln))
            i += 2
            continue
    i += 1

print(f"candidate chunks: {len(hits)}")
prev_end = 0
for off, cid, ln in hits:
    gap = "" if off == prev_end else f"  <-gap {off - prev_end}"
    print(f"  {off:6d} (0x{off:05x})  {CHUNKS[cid]:<24} len={ln:<8}{gap}")
    prev_end = off + 6 + ln
print(f"\nlast end {prev_end}, file {n}, trailing {n - prev_end}")
print("\ncounts:", dict(Counter(CHUNKS[c] for _, c, _ in hits)))
