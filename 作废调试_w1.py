# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=30):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== port 80 ===")
print(run("netstat -tlnp 2>/dev/null | grep -E ':80 |:80$|:8080' | head -10"))
print("=== http head ===")
print(run("curl -s -m 5 -D - -o /dev/null http://127.0.0.1/ 2>&1 | head -12"))
print("=== body head ===")
print(run("curl -s -m 5 http://127.0.0.1/ 2>&1 | head -c 600"))
c.close()
