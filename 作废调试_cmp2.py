# -*- coding: utf-8 -*-
import sys
from naoqi import ALProxy
p = ALProxy("ALPreferenceManager", "192.168.0.88", 9559)
for dom in ("com.aldebaran.wizard", "com.aldebaran.robotwebpage"):
    try:
        pairs = p.getValueList(dom)
    except Exception as e:
        print("%-32s ERR %s" % (dom, str(e)[:70]))
        continue
    print("[%s] %d keys" % (dom, len(pairs)))
    for k, v in sorted(pairs):
        print("   %-16s = %r" % (k, v))
sys.stdout.flush()
