# -*- coding: utf-8 -*-
import sys
from naoqi import ALProxy
t = ALProxy("ALTabletService", "192.168.0.93", 9559)
ms = sorted(t.getMethodList())
print("count", len(ms))
for m in ms:
    print(" ", m)
sys.stdout.flush()
