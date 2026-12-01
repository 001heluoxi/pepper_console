# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=10, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== uptime ===")
print(run("uptime"))
print("=== 自启动配置 ===")
print(run("grep -n 'pepper_boot_home\\|^\\[' /home/nao/naoqi/preferences/autoload.ini"))
print("=== 脚本与禁用文件 ===")
print(run("ls -l /home/nao/pepper_boot_home.py /home/nao/.pepper_boot_home_disabled 2>&1"))
print("=== 脚本日志尾部 ===")
print(run("tail -12 /home/nao/pepper_boot_home.log 2>/dev/null || echo '(no log)'"))
print("=== 运行行为 ===")
print(run("qicli call ALBehaviorManager.getRunningBehaviors 2>&1 | tail -2"))
c.close()
