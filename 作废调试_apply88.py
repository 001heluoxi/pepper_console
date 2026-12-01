# -*- coding: utf-8 -*-
import sys, time
from naoqi import ALProxy

IP = "192.168.0.88"
p = ALProxy("ALPreferenceManager", IP, 9559)

def g(dom, k):
    try:
        return repr(p.getValue(dom, k))
    except Exception as e:
        return "ERR %s" % str(e)[:50]

print("BEFORE")
print("  CurrentPage  :", g("com.aldebaran.robotwebpage", "CurrentPage"))
print("  MainState    :", g("com.aldebaran.robotwebpage", "MainState"))
print("  wizard.state :", g("com.aldebaran.wizard", "state"))

print("SET")
p.setValue("com.aldebaran.wizard", "state", "finished")
p.setValue("com.aldebaran.robotwebpage", "CurrentPage", "menu.root.myrobot")
p.setValue("com.aldebaran.robotwebpage", "MainState", "menu")
time.sleep(0.3)
p.update()
time.sleep(1.0)

print("AFTER")
print("  CurrentPage  :", g("com.aldebaran.robotwebpage", "CurrentPage"))
print("  MainState    :", g("com.aldebaran.robotwebpage", "MainState"))
print("  wizard.state :", g("com.aldebaran.wizard", "state"))
sys.stdout.flush()
