# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== nginx conf ===")
print(run("grep -E 'root|index|location|proxy_pass' /etc/nginx/sites-enabled/* /etc/nginx/nginx.conf 2>/dev/null | head -40"))
print("=== nginx root dir ===")
print(run("ls -la /usr/share/nginx/html 2>/dev/null | head -20; echo ---; ls -la /opt/nginx 2>/dev/null | head"))
c.close()
