# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.93", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
def run(cmd, t=60):
    i, o, e = c.exec_command(cmd, timeout=t)
    return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
print("=== 最近3分钟被写的文件 ===")
print(run("find /home/nao -mmin -3 -type f 2>/dev/null | grep -v '/.cache/' | head -15"))
print("=== 当前域内全部键 ===")
print(run("qicli call ALPreferenceManager.getValueList 'com.aldebaran.robotwebpage' 2>&1 | grep -v '^\\[' | tail -10"))
c.close()
