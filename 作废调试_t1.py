# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=40):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()

print("=== adb 是否存在 ===")
print(run("which adb; ls -l /usr/bin/adb /opt/aldebaran/bin/adb 2>/dev/null"))
print("=== USB 网段 ===")
print(run("ip -4 addr show usb0 2>/dev/null | head -5; ip route | head -5"))
print("=== 平板 IP 可达性 ===")
print(run("ping -c 1 -W 1 198.18.0.2 2>&1 | tail -2"))
print("=== 平板 5555 ===")
print(run("timeout 3 bash -c '</dev/tcp/198.18.0.2/5555' && echo OPEN || echo CLOSED"))
c.close()
