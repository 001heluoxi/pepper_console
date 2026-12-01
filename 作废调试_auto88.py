# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== 自启动行为 ===")
print(run("qicli call ALBehaviorManager.getAutoloadedBehaviors 2>&1 | tail -5"))
print("=== 含 qicli/launcher 的启动脚本 ===")
print(run("grep -rl 'launcher-3f6d44\\|boot-config' /home/nao/.config /home/nao/naoqi /etc/init.d /etc/systemd /etc/rc.local /home/nao/bin 2>/dev/null | head -10"))
print("=== crontab ===")
print(run("crontab -l 2>&1 | head -10"))
print("=== autoload.ini ===")
print(run("ls -la /home/nao/naoqi/preferences/autoload.ini 2>/dev/null; grep -n 'Behavior\\|boot-config' /home/nao/naoqi/preferences/autoload.ini 2>/dev/null | head"))
c.close()
