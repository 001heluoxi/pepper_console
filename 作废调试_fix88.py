# -*- coding: utf-8 -*-
import sys, time
from naoqi import ALProxy

IP = "192.168.0.88"
pref = ALProxy("ALPreferenceManager", IP, 9559)

def g(k):
    try:
        return repr(pref.getValue("com.aldebaran.robotwebpage", k))
    except Exception as e:
        return "ERR " + str(e)[:60]

print("CurrentPage :", g("CurrentPage"))
print("MainState   :", g("MainState"))
print("EulaVersion :", g("EulaVersion"))
try:
    print("wizard.state:", repr(pref.getValue("com.aldebaran.wizard", "state")))
except Exception as e:
    print("wizard.state: ERR", str(e)[:60])

try:
    bm = ALProxy("ALBehaviorManager", IP, 9559)
    print("running     :", bm.getRunningBehaviors())
except Exception as e:
    print("running ERR", str(e)[:80])
sys.stdout.flush()
