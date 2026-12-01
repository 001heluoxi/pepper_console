# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=90):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== getPref 实现 ===")
print(run("grep -rn 'getPref\\s*[:=]\\|function getPref\\|setPref' /home/nao/.local/share/PackageManager/apps/robot-page/html/js/ 2>/dev/null | head -15"))
print("=== services 目录 ===")
print(run("ls /home/nao/.local/share/PackageManager/apps/robot-page/html/js/core/services/ 2>&1"))
print("=== pageList wizard 首项 ===")
print(run("grep -n -A20 'pageList' /home/nao/.local/share/PackageManager/apps/robot-page/html/js/states/core.js | head -40"))
c.close()
