# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=90):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== 谁跳到 wizard ===")
print(run("grep -rn \"wizard.network\\|go('wizard\\|state.go(\\\"wizard\\|/wizard/network\" /home/nao/.local/share/PackageManager/apps/robot-page/html/js/ 2>/dev/null | head -25"))
print("=== states/core.js wizard.network 定义 ===")
print(run("grep -n -A6 -B2 \"wizard/network\" /home/nao/.local/share/PackageManager/apps/robot-page/html/js/states/core.js | head -40"))
c.close()
