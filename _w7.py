# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=120):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== nginx full conf ===")
print(run("cat /etc/nginx/nginx.conf | head -90"))
print("=== stage.html 里有 wizard 吗 ===")
print(run("grep -c 'wizard' /home/nao/.local/share/PackageManager/apps/robot-page/html/stage.html 2>/dev/null; grep -o 'wizard/[a-z]*' /home/nao/.local/share/PackageManager/apps/robot-page/html/stage.html 2>/dev/null | sort -u | head"))
c.close()
