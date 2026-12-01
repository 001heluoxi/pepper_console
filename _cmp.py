# -*- coding: utf-8 -*-
import sys
from naoqi import ALProxy

def dump(ip):
    print("=" * 20, ip)
    p = ALProxy("ALPreferenceManager", ip, 9559)
    for dom in ("com.aldebaran.wizard", "com.aldebaran.robotwebpage"):
        try:
            pairs = p.getValueList(dom)
        except Exception as e:
            print("  %-32s ERR %s" % (dom, str(e)[:50]))
            continue
        print("  [%s] %d keys" % (dom, len(pairs)))
        for k, v in sorted(pairs):
            print("     %-16s = %r" % (k, v))
dump("192.168.0.93")
dump("192.168.0.88")
sys.stdout.flush()
