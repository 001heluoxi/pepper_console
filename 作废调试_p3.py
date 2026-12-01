# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== pageList / myrobot 定义 ===")
print(run("grep -n 'myrobot\\|pageList\\[' /home/nao/.local/share/PackageManager/apps/robot-page/html/js/states/core.js | head -20"))
print("=== MainState 用法 ===")
print(run("grep -rn 'MainState' /home/nao/.local/share/PackageManager/apps/robot-page/html/js/ | head -10"))
c.close()
