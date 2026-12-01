# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== 从机器人看平板端口 ===")
for p in (80, 443, 5037, 5555, 8080, 9000, 38181):
    r = run("timeout 2 bash -c '</dev/tcp/198.18.0.2/%d' 2>/dev/null && echo OPEN || echo closed" % p)
    print("198.18.0.2:%-6d %s" % (p, r))
print("=== HTTP 探测 ===")
print(run("curl -s -m 3 -o /dev/null -w 'http80=%{http_code}\\n' http://198.18.0.2/ ; curl -s -m 3 -o /dev/null -w 'http8080=%{http_code}\\n' http://198.18.0.2:8080/"))
c.close()
