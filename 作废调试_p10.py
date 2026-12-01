# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=90):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== 历史启动策略 ===")
print(run("grep -n 'Boot policy\\|Starting \\.\\.\\.' /home/nao/.local/share/PackageManager/apps/boot-config/logs/ALBootConfig.log | tail -12"))
print("=== 06:02 前后上下文 ===")
print(run("grep -E '^2026-11-30 06:0[12]:' /home/nao/.local/share/PackageManager/apps/boot-config/logs/ALBootConfig.log | grep -iE 'bootconfig|behavior|focus|wizard|config' | head -25"))
c.close()
