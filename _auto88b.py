# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== autoload.ini ===")
print(run("cat /home/nao/naoqi/preferences/autoload.ini"))
print("=== 搜 qicli 启动脚本 ===")
print(run("grep -rls 'ALTabletService.loadApplication\\|stopBehavior' /home/nao /etc 2>/dev/null | head -10"))
print("=== 搜 boot-config 引用 ===")
print(run("grep -rls 'boot-config' /home/nao /etc 2>/dev/null | grep -v 'PackageManager/apps/boot-config\\|\\.log' | head -10"))
c.close()
