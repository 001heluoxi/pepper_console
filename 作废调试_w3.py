# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== robot-page ===")
print(run("ls -la /home/nao/.local/share/PackageManager/apps/robot-page/ 2>&1 | head -20"))
print("=== html ===")
print(run("ls -la /home/nao/.local/share/PackageManager/apps/robot-page/html/ 2>&1 | head -20"))
print("=== all apps ===")
print(run("ls -1 /home/nao/.local/share/PackageManager/apps/ 2>&1 | head -40"))
c.close()
