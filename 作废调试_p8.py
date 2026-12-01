# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== logs ===")
print(run("ls -lat /home/nao/.local/share/PackageManager/apps/boot-config/logs/ | head -10"))
print("=== 最新日志尾部 ===")
print(run("tail -40 $(ls -t /home/nao/.local/share/PackageManager/apps/boot-config/logs/* 2>/dev/null | head -1) 2>&1"))
c.close()
