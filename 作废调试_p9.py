# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=90):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== ALBootconfig 相关（前30条）===")
print(run("grep -i 'albootconfig' /home/nao/.local/share/PackageManager/apps/boot-config/logs/ALBootConfig.log | grep -v 'vision\\.\\|audio\\.' | head -30"))
print("=== 启动原因关键词 ===")
print(run("grep -iE 'need.*(config|wizard)|wizard.*(state|need)|network.*(not|un)\\w*config|first boot|reason' /home/nao/.local/share/PackageManager/apps/boot-config/logs/ALBootConfig.log | head -20"))
c.close()
