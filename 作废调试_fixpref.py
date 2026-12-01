# -*- coding: utf-8 -*-
import paramiko, time
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

def q(meth, *args):
    a = " ".join('"%s"' % x for x in args)
    return run("qicli call ALPreferenceManager.%s %s 2>&1 | grep -v '^\\[' | tail -3" % (meth, a))

print("BEFORE CurrentPage:", q("getValue", "com.aldebaran.robotwebpage", "CurrentPage"))
print("BEFORE MainState  :", q("getValue", "com.aldebaran.robotwebpage", "MainState"))

print("SET CurrentPage ->", q("setValue", "com.aldebaran.robotwebpage", "CurrentPage", "menu.root.myrobot"))
print("SET MainState   ->", q("setValue", "com.aldebaran.robotwebpage", "MainState", "menu"))
time.sleep(0.3)
print("UPDATE          ->", q("update"))
time.sleep(1.0)

print("AFTER  CurrentPage:", q("getValue", "com.aldebaran.robotwebpage", "CurrentPage"))
print("AFTER  MainState  :", q("getValue", "com.aldebaran.robotwebpage", "MainState"))
print("AFTER  wizard.state:", q("getValue", "com.aldebaran.wizard", "state"))
c.close()
