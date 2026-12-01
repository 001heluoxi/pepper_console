# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== boot-config 目录 ===")
print(run("ls -la /home/nao/.local/share/PackageManager/apps/boot-config/ 2>&1 | head -15"))
print("=== manifest ===")
print(run("cat /home/nao/.local/share/PackageManager/apps/boot-config/manifest.xml 2>&1 | head -30"))
print("=== 当前运行行为 ===")
print(run("qicli call ALBehaviorManager.getRunningBehaviors 2>&1 | tail -3"))
print("=== autostart 配置 ===")
print(run("grep -rl 'boot-config' /home/nao/.config/naoqi /home/nao/.local/share/naoqi 2>/dev/null | head -5"))
c.close()
