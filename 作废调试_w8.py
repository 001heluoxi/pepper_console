# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=180):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== 全盘搜 wizard/network ===")
print(run("grep -rls --binary-files=without-match 'wizard/network' /home/nao/.local /opt/aldebaran /usr/share 2>/dev/null | head -15"))
c.close()
