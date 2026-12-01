# -*- coding: utf-8 -*-
"""把 Choregraphe 的 OGRE MeshSerializer v1.8 二进制转成 glTF/GLB。

重点是**保住材质**：Choregraphe 渲染 Pepper 时，脸部/耳朵/扬声器是贴图叠加、
轮子是黑色橡胶、胸前平板是屏幕、躯干里还有一处蓝色 LED。
早先的版本把所有 submesh 塞进一个白材质，模型成了纯白石膏像。

用法：python tools/ogre2glb.py <meshes 目录> <输出目录>
"""
import struct
import os
import sys
import json
import glob

# 来自 meshes/juliette.material，颜色取 diffuse，粗糙度按 specular 强度估
MAT_DEF = {
    'milky_white':      dict(color=(0.80, 0.80, 0.80), rough=0.62, metal=0.00),
    'shiny_white':      dict(color=(0.84, 0.84, 0.84), rough=0.28, metal=0.06),
    'black':            dict(color=(0.045, 0.045, 0.05), rough=0.55, metal=0.10),
    'blue_led':         dict(color=(0.04, 0.38, 0.64), rough=0.35, metal=0.00,
                             emissive=(0.02, 0.28, 0.55)),
    'transparent':      dict(color=(1.0, 1.0, 1.0), rough=0.16, metal=0.00,
                             tex='juliette_tab.jpg'),          # 胸前平板
    'ear_tex':          dict(color=(1.0, 1.0, 1.0), rough=0.60, metal=0.00,
                             tex='juliette_ear.png', blend=True),
    'face_tex':         dict(color=(1.0, 1.0, 1.0), rough=0.50, metal=0.00,
                             tex='juliette_face.png', blend=True),
    'head_speaker_tex': dict(color=(1.0, 1.0, 1.0), rough=0.60, metal=0.00,
                             tex='juliette_head_speaker.png', blend=True),
}
FALLBACK = 'milky_white'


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
        raise RuntimeError('vertex data short: %d+%d > %d' % (vstart, need, len(b)))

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


def build_glb(verts, subs, name, tex_dir):
    nv = len(verts)
    pos = bytearray(); nrm = bytearray(); uvs = bytearray()
    minv = [1e9] * 3; maxv = [-1e9] * 3
    for (px, py, pz, nx, ny, nz, u, v) in verts:
        pos += struct.pack('<3f', px, py, pz)
        nrm += struct.pack('<3f', nx, ny, nz)
        # OGRE 与 glTF 的纹理坐标原点都在左上角，UV 直接照搬。
        # 早先按 OpenGL 的「v 朝上」翻成 1-v，结果胸前屏幕文字镜像、脸部上下颠倒，
        # 五种 UV 变换并排比对之后才确认这一版是对的。
        uvs += struct.pack('<2f', u, v)
        for k, val in enumerate((px, py, pz)):
            if val < minv[k]: minv[k] = val
            if val > maxv[k]: maxv[k] = val

    blobs = []
    views = []
    accessors = []

    def add_view(data, target=None):
        off = sum(len(x) for x in blobs)
        p = pad4(b''.join(blobs))
        if p:
            blobs.append(b'\x00' * p)
            off += p
        blobs.append(bytes(data))
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target:
            v["target"] = target
        views.append(v)
        return len(views) - 1

    idx_acc = []
    for mat, idx in subs:
        if max(idx) > 65535:
            data = struct.pack('<%dI' % len(idx), *idx)
            ct = 5125
        else:
            data = struct.pack('<%dH' % len(idx), *idx)
            ct = 5123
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

    # ---- 材质与贴图 ----
    mat_names = []
    for m, _ in subs:
        if m not in mat_names:
            mat_names.append(m)

    images, samplers, textures = [], [], []
    tex_index = {}
    mats_json = []
    for mn in mat_names:
        d = MAT_DEF.get(mn) or MAT_DEF[FALLBACK]
        pbr = {
            "baseColorFactor": list(d["color"]) + [1.0],
            "metallicFactor": d.get("metal", 0.0),
            "roughnessFactor": d.get("rough", 0.6),
        }
        mj = {"name": mn, "doubleSided": True, "pbrMetallicRoughness": pbr}
        if d.get("emissive"):
            mj["emissiveFactor"] = list(d["emissive"])
        tex = d.get("tex")
        if tex:
            # 贴图放在 meshes/ 下，网格在 meshes/juliette/ 里，两边都找一下
            path = os.path.join(tex_dir, tex)
            if not os.path.exists(path):
                path = os.path.join(os.path.dirname(os.path.abspath(tex_dir)), tex)
            if os.path.exists(path):
                if tex not in tex_index:
                    raw = open(path, 'rb').read()
                    bv = add_view(raw)
                    images.append({
                        "bufferView": bv,
                        "mimeType": "image/png" if tex.lower().endswith('.png') else "image/jpeg"
                    })
                    samplers.append({"magFilter": 9729, "minFilter": 9987,
                                     "wrapS": 10497, "wrapT": 10497})
                    textures.append({"source": len(images) - 1,
                                     "sampler": len(samplers) - 1})
                    tex_index[tex] = len(textures) - 1
                pbr["baseColorTexture"] = {"index": tex_index[tex]}
                pbr["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
                if d.get("blend"):
                    # 脸部/耳部/扬声器贴图只有图案部分不透明，其余要透出白色头壳。
                    # 用 alpha test 而不是 BLEND：省掉透明排序，软渲染也不容易崩
                    mj["alphaMode"] = "MASK"
                    mj["alphaCutoff"] = 0.5
                mj["doubleSided"] = False
        mats_json.append(mj)

    prims = []
    for k, (mat, idx) in enumerate(subs):
        prims.append({"attributes": {"POSITION": aP, "NORMAL": aN, "TEXCOORD_0": aT},
                      "indices": idx_acc[k], "material": mat_names.index(mat), "mode": 4})

    js = {
        "asset": {"version": "2.0", "generator": "ogre2glb"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": prims}],
        "materials": mats_json,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": sum(len(x) for x in blobs)}]
    }
    if images:
        js["images"] = images
        js["samplers"] = samplers
        js["textures"] = textures

    jb = json.dumps(js, separators=(',', ':')).encode()
    jb += b' ' * pad4(jb)
    bb = b''.join(blobs)
    bb += b'\x00' * pad4(bb)

    out = bytearray()
    total = 12 + 8 + len(jb) + 8 + len(bb)
    out += struct.pack('<III', 0x46546C67, 2, total)
    out += struct.pack('<II', len(jb), 0x4E4F534A) + jb
    out += struct.pack('<II', len(bb), 0x004E4942) + bb
    return bytes(out), nv, sum(len(s[1]) // 3 for s in subs), minv, maxv, mat_names


def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    files = sorted(glob.glob(os.path.join(src, '*.mesh')))
    print('%-16s%7s%7s%7s%6s  %10s%10s  %s' % (
        'file', 'verts', 'tris', 'stride', 'subs', 'raw', 'glb', 'bbox (m)'))
    ok = 0
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        try:
            verts, subs, stride = parse_mesh(f)
            glb, nv, nt, mn, mx, mats = build_glb(verts, subs, name, src)
            open(os.path.join(dst, name + '.glb'), 'wb').write(glb)
            dims = ' x '.join('%.3f' % (mx[i] - mn[i]) for i in range(3))
            print('%-16s%7d%7d%7d%6d  %10d%10d  %s  %s' % (
                name, nv, nt, stride, len(subs),
                os.path.getsize(f), len(glb), dims, ','.join(mats)))
            ok += 1
        except Exception as e:
            print('%-16s  FAILED: %s' % (name, e))
    print('\n%d/%d converted' % (ok, len(files)))


if __name__ == '__main__':
    main()
