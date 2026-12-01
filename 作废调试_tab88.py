# -*- coding: utf-8 -*-
import paramiko, time
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

for attempt in range(3):
    v = run("qicli call ALTabletService.version 2>&1 | tail -2")
    print("try%d version: %s" % (attempt + 1, v.replace("\n", " ")[:120]))
    if "3." in v or "2." in v:
        break
    time.sleep(2)

print("wifi   :", run("qicli call ALTabletService.getWifiStatus 2>&1 | tail -1"))
print("webview:", run("qicli call ALTabletService.executeJS 'document.title' 2>&1 | tail -2"))
c.close()
