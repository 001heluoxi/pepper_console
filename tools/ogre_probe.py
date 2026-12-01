import struct, sys, os

CHUNKS = {
    0x1000: "M_HEADER",
    0x3000: "M_MESH",
    0x4000: "M_SUBMESH",
    0x4100: "M_SUBMESH_NAME_TABLE",
    0x4110: "M_SUBMESH_NAME_TABLE_ELEMENT",
    0x4200: "M_EDGE_LISTS",
    0x4210: "M_EDGE_LIST_LOD",
    0x4211: "M_EDGE_GROUP",
    0x4300: "M_POSITIONS",
    0x4400: "M_NORMALS",
    0x5000: "M_GEOMETRY",
    0x5100: "M_GEOMETRY_VERTEX_DECLARATION",
    0x5110: "M_GEOMETRY_VERTEX_ELEMENT",
    0x5200: "M_GEOMETRY_VERTEX_BUFFER",
    0x5210: "M_GEOMETRY_VERTEX_BUFFER_DATA",
    0x5300: "M_GEOMETRY_INDEX_BUFFER",
    0x6000: "M_MESH_SKELETON_LINK",
    0x7000: "M_MESH_BONE_ASSIGNMENT",
    0x8000: "M_MESH_LOD_LEVEL",
    0x8100: "M_MESH_LOD_USAGE",
    0x8110: "M_MESH_LOD_MANUAL",
    0x8120: "M_MESH_LOD_GENERATED",
    0x9000: "M_MESH_BOUNDS",
    0xA000: "M_SUBMESH_OPERATION",
    0xB000: "M_SUBMESH_BONE_ASSIGNMENT",
    0xC000: "M_MESH_EXTREME_POINT",
    0xD000: "M_SUBMESH_TEXTURE_ALIAS",
}

DATA_CHUNKS = {0x4300, 0x4400, 0x5210}


def name(cid):
    return CHUNKS.get(cid, f"UNKNOWN_0x{cid:04X}")


def walk(buf, off, end, depth, out, maxdepth=4):
    while off + 2 <= end:
        cid = struct.unpack_from("<H", buf, off)[0]
        start = off
        if cid == 0x1000:
            nul = buf.find(b"\x00", off + 2)
            nl = buf.find(b"\n", off + 2)
            stop = min(x for x in (nul, nl) if x >= 0) if (nul >= 0 or nl >= 0) else off + 2
            txt = buf[off + 2:stop].decode("latin-1", "replace")
            out.append(f"{'  ' * depth}[0x{cid:04X}] M_HEADER  '{txt}'")
            off = stop + 1
            continue
        if off + 6 > end:
            break
        length = struct.unpack_from("<I", buf, off + 2)[0]
        body = off + 6
        if body + length > end or length == 0:
            out.append(f"{'  ' * depth}[0x{cid:04X}] {name(cid)}  len={length} (STOP)")
            break
        out.append(f"{'  ' * depth}[0x{cid:04X}] {name(cid)}  len={length}")
        if cid not in DATA_CHUNKS and depth < maxdepth:
            walk(buf, body, body + length, depth + 1, out, maxdepth)
        off = body + length


for path in sys.argv[1:]:
    buf = open(path, "rb").read()
    out = [f"=== {os.path.basename(path)}  ({len(buf)} bytes) ==="]
    walk(buf, 0, len(buf), 0, out)
    print("\n".join(out))
    print()
