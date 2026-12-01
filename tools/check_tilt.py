# -*- coding: utf-8 -*-
"""算 urdf 零位下躯干相对底盘（Tibia）的倾角，纯 python 不用 numpy。

用法：python tools/check_tilt.py
基准值应为 0°——零位时躯干是严格竖直的，模型一旦侧看是弯的，
就说明锁定基准或关节符号有问题，不是 urdf 的锅。
"""
import os
import re
import math
import sys

# 默认找 ../pepper.urdf（控制台布局），也可显式传：python tools/check_tilt.py 网页/pepper.urdf
SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pepper.urdf"))


def mat_mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def R(rpy):
    return mat_mul(Rz(rpy[2]), mat_mul(Ry(rpy[1]), Rx(rpy[0])))


def T(M):  # 转置
    return [[M[j][i] for j in range(3)] for i in range(3)]


def parse():
    s = open(SRC, encoding="utf-8").read()
    J = {}
    for m in re.finditer(r'<joint name="([^"]+)" type="([^"]+)">(.*?)</joint>', s, re.S):
        n, t, b = m.group(1), m.group(2), m.group(3)
        xyz, rpy, axis = [0, 0, 0], [0, 0, 0], [0, 0, 1]
        o = re.search(r"<origin([^/]*)/>", b)
        if o:
            xs = re.search(r'xyz="([^"]*)"', o.group(1))
            rs = re.search(r'rpy="([^"]*)"', o.group(1))
            if xs:
                xyz = [float(v) for v in xs.group(1).split()]
            if rs:
                rpy = [float(v) for v in rs.group(1).split()]
        a = re.search(r"<axis([^/]*)/>", b)
        if a:
            axs = re.search(r'xyz="([^"]*)"', a.group(1))
            if axs:
                axis = [float(v) for v in axs.group(1).split()]
        J[n] = dict(t=t, xyz=xyz, rpy=rpy, axis=axis)
    return J


J = parse()
for n in ("HipRoll", "HipPitch", "KneePitch", "WheelB"):
    j = J[n]
    print("%-12s xyz=%s  rpy=%s  axis=%s" % (n, j["xyz"], j["rpy"], j["axis"]))

# 零位链路 Tibia -> Pelvis -> Hip -> torso
Rk = R(J["KneePitch"]["rpy"])
Rh = R(J["HipPitch"]["rpy"])
Rr = R(J["HipRoll"]["rpy"])
M = mat_mul(T(Rr), mat_mul(T(Rh), T(Rk)))
up = [M[i][2] for i in range(3)]
ang = math.degrees(math.acos(max(-1.0, min(1.0, up[2]))))
print("")
print("零位：躯干 z 轴 = [%.4f %.4f %.4f]，与竖直夹角 = %.1f°" % (up[0], up[1], up[2], ang))
