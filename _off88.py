# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== 脚本尾部 ===")
print(run("tail -25 /home/nao/pepper_boot_home.py"))
print("=== 备份并注释 autoload.ini ===")
print(run("cp -a /home/nao/naoqi/preferences/autoload.ini /home/nao/naoqi/preferences/autoload.ini.bak-20261130 && "
          "sed -i 's#^/home/nao/pepper_boot_home.py#\\#/home/nao/pepper_boot_home.py  \\# disabled 2026-11-30#' /home/nao/naoqi/preferences/autoload.ini && "
          "touch /home/nao/.pepper_boot_home_disabled && echo done"))
print("=== 修改后 ===")
print(run("cat /home/nao/naoqi/preferences/autoload.ini"))
print("=== 开关文件 ===")
print(run("ls -l /home/nao/.pepper_boot_home_disabled"))
c.close()
