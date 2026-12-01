# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== prefs.db 落盘 ===")
print(run("strings /home/nao/.local/share/PreferenceManager/prefs.db 2>/dev/null | grep -E 'myrobot|wizardstate|MainState|finished' | head -10"))
print("=== 运行行为 ===")
print(run("qicli call ALBehaviorManager.getRunningBehaviors 2>&1 | tail -2"))
print("=== 首页 HTTP ===")
print(run("curl -s -o /dev/null -w '%{http_code} %{size_download}B\\n' -m 5 http://127.0.0.1/"))
print("=== 平板亮度/网络 ===")
print(run("qicli call ALTabletService.getBrightness 2>&1 | tail -1; qicli call ALTabletService.getWifiStatus 2>&1 | tail -1"))
c.close()
