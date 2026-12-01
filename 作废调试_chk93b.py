# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=10, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== 本次开机的 boot-config 记录 ===")
print(run("grep 'ALBootconfig' /home/nao/.local/share/PackageManager/apps/boot-config/logs/ALBootConfig.log 2>/dev/null | grep -v 'vision\\.\\|audio\\.' | tail -12"))
print("=== 网页偏好 ===")
for k in ("CurrentPage", "MainState"):
    print(k, "=", run("qicli call ALPreferenceManager.getValue 'com.aldebaran.robotwebpage' '%s' 2>&1 | tail -1" % k))
print("wizard.state =", run("qicli call ALPreferenceManager.getValue 'com.aldebaran.wizard' 'state' 2>&1 | tail -1"))
print("=== 首页 ===")
print(run("curl -s -o /dev/null -w '%{http_code} %{size_download}B\\n' -m 5 http://127.0.0.1/"))
c.close()
