# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print(run("sed -n '75,200p' /home/nao/pepper_boot_home.py"))
print("=== log tail ===")
print(run("tail -20 /home/nao/pepper_boot_home.log 2>/dev/null"))
c.close()
