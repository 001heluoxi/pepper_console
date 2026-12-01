# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== pepper_boot_home.py ===")
print(run("cat /home/nao/pepper_boot_home.py"))
print("=== 文件信息 ===")
print(run("ls -l /home/nao/pepper_boot_home.py*"))
c.close()
