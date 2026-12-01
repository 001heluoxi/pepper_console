# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=10, look_for_keys=False, allow_agent=False)
def run(cmd, t=25):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("whoami:", run("whoami"))
print("passwd entry:", run("getent passwd nao"))
print("sudo test:", run("echo nao | sudo -S -p '' id 2>&1 | tail -2"))
c.close()
