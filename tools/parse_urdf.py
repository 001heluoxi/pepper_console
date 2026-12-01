"""从 pepper.urdf 抽出关节树，生成前端可直接读的 skeleton.json。

用法：
    python tools/parse_urdf.py [urdf 路径] [输出 json 路径]
不给参数时按原控制台的默认位置（../pepper.urdf -> ../assets/skeleton.json）。
"""
import re, json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, '..', 'pepper.urdf')
s = open(src, encoding='utf-8').read()

joints = []
for m in re.finditer(r'<joint\s+name="([^"]+)"\s+type="([^"]+)"\s*>(.*?)</joint>', s, re.S):
    name, typ, body = m.group(1), m.group(2), m.group(3)
    pm = re.search(r'<parent\s+link="([^"]+)"', body)
    cm = re.search(r'<child\s+link="([^"]+)"', body)
    if not pm or not cm:
        continue
    om = re.search(r'<origin([^>]*)/?>', body)
    am = re.search(r'<axis\s+xyz="([^"]+)"', body)
    lm = re.search(r'<limit([^>]*)/?>', body)
    xyz, rpy = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    if om:
        t = om.group(1)
        mx = re.search(r'xyz="([^"]+)"', t)
        mr = re.search(r'rpy="([^"]+)"', t)
        if mx: xyz = [float(v) for v in mx.group(1).split()]
        if mr: rpy = [float(v) for v in mr.group(1).split()]
    axis = [float(v) for v in am.group(1).split()] if am else [0, 0, 1]
    lim = {}
    if lm:
        for k in ('lower', 'upper'):
            mm = re.search(k + r'="([^"]+)"', lm.group(1))
            if mm: lim[k] = float(mm.group(1))
    joints.append({'name': name, 'type': typ, 'parent': pm.group(1), 'child': cm.group(1),
                   'xyz': xyz, 'rpy': rpy, 'axis': axis, 'limit': lim})

children = {j['child'] for j in joints}
parents = {j['parent'] for j in joints}
links = sorted({j['child'] for j in joints} | parents)
roots = sorted(parents - children)

out = {'roots': roots, 'links': links, 'joints': joints}
dst = (sys.argv[2] if len(sys.argv) > 2
       else os.path.join(here, '..', 'assets', 'skeleton.json'))
os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print(f'joints {len(joints)}, links {len(links)}, roots {roots}')
print('driven joints (name -> child):')
for j in joints:
    if j['type'] != 'fixed':
        print(f"  {j['name']:<22} -> {j['child']}")
print()
print('hand/finger links:')
for l in links:
    if any(k in l.lower() for k in ('hand', 'phal', 'finger', 'wrist')):
        print('  ', l)
print()
print('wheel links:')
for l in links:
    if 'wheel' in l.lower():
        print('  ', l)
