import struct, os, sys, json, glob

def u16(b, o): return struct.unpack_from('<H', b, o)[0]
def u32(b, o): return struct.unpack_from('<I', b, o)[0]

def find_chunk(b, start, end, cid, strict=True):
    o = start
    while o + 6 <= end:
        if u16(b, o) == cid:
            ln = u32(b, o + 2)
            if strict:
                if 0 < ln <= len(b) - o:
                    return o, ln
            else:
                if 0 < ln < len(b):
                    return o, ln
        o += 1
    return -1, 0

def parse_mesh(path):
    b = open(path, 'rb').read()
    mo, _ = find_chunk(b, 0, 120, 0x3000, strict=False)
    if mo < 0:
        raise RuntimeError('no M_MESH')
    mbody = mo + 6
    go, gl = find_chunk(b, mbody, len(b), 0x5000)
    if go < 0:
        raise RuntimeError('no M_GEOMETRY')
    gbody = go + 6
    gend = go + gl
    vc = u32(b, gbody)

    vo, vl = find_chunk(b, gbody, gend, 0x5210)
    if vo < 0:
        raise RuntimeError('no VERTEX_BUFFER_DATA')
    stride = u16(b, vo - 2)
    vstart = vo + 6
    need = vc * stride
    if vstart + need > len(b):
        raise RuntimeError(f'vertex data short: {vstart}+{need} > {len(b)}')

    verts = []
    for i in range(vc):
        o = vstart + i * stride
        px, py, pz, nx, ny, nz = struct.unpack_from('<6f', b, o)
        u, v = struct.unpack_from('<2f', b, o + 24)
        verts.append((px, py, pz, nx, ny, nz, u, v))

    subs = []
    o = gend
    while o < len(b):
        so, sl = find_chunk(b, o, len(b), 0x4000)
        if so < 0:
            break
        body = so + 6
        e = b.find(b'\n', body, min(body + 64, len(b)))
        if e < 0:
            o = so + 2
            continue
        mat = b[body:e].decode('latin-1').strip()
        if not mat or not mat.isprintable():
            o = so + 2
            continue
        p = e + 1
        p += 1
        icount = u32(b, p)
        p += 4
        found = None
        for d in range(0, 6):
            if p + d + icount * 2 > len(b):
                break
            idx = struct.unpack_from('<%dH' % icount, b, p + d)
            if max(idx) < vc:
                found = idx
                break
        if found:
            subs.append((mat, found))
        o = so + sl
    return verts, subs, stride

def pad4(x):
    return (-len(x)) % 4

def build_glb(verts, subs, base_color, name):
    nv = len(verts)
    pos = bytearray(); nrm = bytearray(); uvs = bytearray()
    minv = [1e9] * 3; maxv = [-1e9] * 3
    for (px, py, pz, nx, ny, nz, u, v) in verts:
        pos += struct.pack('<3f', px, py, pz)
        nrm += struct.pack('<3f', nx, ny, nz)
        uvs += struct.pack('<2f', u, v)
        for k, val in enumerate((px, py, pz)):
            if val < minv[k]: minv[k] = val
            if val > maxv[k]: maxv[k] = val

    blobs = []
    views = []
    accessors = []

    def add_view(data, target):
        while len(blobs) and False:
            pass
        off = sum(len(x) for x in blobs)
        p = pad4(b''.join(blobs))
        if p:
            blobs.append(b'\x00' * p)
            off += p
        blobs.append(bytes(data))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
        return len(views) - 1

    idx_acc = []
    for mat, idx in subs:
        idx32 = idx if max(idx) > 65535 else None
        if idx32 is None:
            data = struct.pack('<%dH' % len(idx), *idx)
            ct = 5123
        else:
            data = struct.pack('<%dI' % len(idx), *idx)
            ct = 5125
        vw = add_view(data, 34963)
        accessors.append({"bufferView": vw, "componentType": ct,
                          "count": len(idx), "type": "SCALAR"})
        idx_acc.append(len(accessors) - 1)

    vp = add_view(pos, 34962)
    accessors.append({"bufferView": vp, "componentType": 5126, "count": nv,
                      "type": "VEC3", "min": minv, "max": maxv})
    aP = len(accessors) - 1

    vn = add_view(nrm, 34962)
    accessors.append({"bufferView": vn, "componentType": 5126, "count": nv, "type": "VEC3"})
    aN = len(accessors) - 1

    vu = add_view(uvs, 34962)
    accessors.append({"bufferView": vu, "componentType": 5126, "count": nv, "type": "VEC2"})
    aT = len(accessors) - 1

    prims = []
    for k, (mat, idx) in enumerate(subs):
        prims.append({"attributes": {"POSITION": aP, "NORMAL": aN, "TEXCOORD_0": aT},
                      "indices": idx_acc[k], "material": 0, "mode": 4})

    js = {
        "asset": {"version": "2.0", "generator": "ogre2glb"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": prims}],
        "materials": [{
            "name": "body",
            "doubleSided": False,
            "pbrMetallicRoughness": {
                "baseColorFactor": list(base_color) + [1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.42
            }
        }],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": sum(len(x) for x in blobs)}]
    }

    jb = json.dumps(js, separators=(',', ':')).encode()
    jb += b' ' * pad4(jb)
    bb = b''.join(blobs)
    bb += b'\x00' * pad4(bb)

    out = bytearray()
    total = 12 + 8 + len(jb) + 8 + len(bb)
    out += struct.pack('<III', 0x46546C67, 2, total)
    out += struct.pack('<II', len(jb), 0x4E4F534A) + jb
    out += struct.pack('<II', len(bb), 0x004E4942) + bb
    return bytes(out), nv, sum(len(s[1]) // 3 for s in subs), minv, maxv

def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    files = sorted(glob.glob(os.path.join(src, '*.mesh')))
    print(f'{"file":<22}{"verts":>7}{"tris":>7}{"stride":>7}{"subs":>6}  {"size_before":>11}{"size_after":>11}  bbox (m)')
    ok = 0
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        try:
            verts, subs, stride = parse_mesh(f)
            glb, nv, nt, mn, mx = build_glb(verts, subs, (0.82, 0.82, 0.80), name)
            outp = os.path.join(dst, name + '.glb')
            open(outp, 'wb').write(glb)
            dims = ' x '.join(f'{mx[i]-mn[i]:.3f}' for i in range(3))
            print(f'{name:<22}{nv:>7}{nt:>7}{stride:>7}{len(subs):>6}  {os.path.getsize(f):>11}{len(glb):>11}  {dims}')
            ok += 1
        except Exception as e:
            print(f'{name:<22}  FAILED: {e}')
    print(f'\n{ok}/{len(files)} converted')

if __name__ == '__main__':
    main()
