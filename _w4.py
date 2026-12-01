# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=90):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== grep wizard/network ===")
print(run("grep -rl 'wizard/network' /home/nao/.local/share/PackageManager/apps/ 2>/dev/null | head -20"))
print("=== grep in robot-page js ===")
print(run("grep -ro 'wizard/[a-z]*' /home/nao/.local/share/PackageManager/apps/robot-page/html/js 2>/dev/null | sort -u | head -20"))
c.close()
