# -*- coding: utf-8 -*-
import sys, paramiko
try:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
    def run(cmd, t=30):
        i, o, e = c.exec_command(cmd, timeout=t)
        return (o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip()
    print("SSH OK")
    print("=== 运行行为 ===")
    print(run("qicli call ALBehaviorManager.getRunningBehaviors 2>&1 | tail -2"))
    print("=== boot-config 日志 tail ===")
    print(run("ls -t /home/nao/.local/share/PackageManager/apps/boot-config/logs/* 2>/dev/null | head -1"))
    print(run("grep -E 'ALBootconfig' $(ls -t /home/nao/.local/share/PackageManager/apps/boot-config/logs/* 2>/dev/null | head -1) 2>/dev/null | grep -v 'vision\\.\\|audio\\.' | tail -12"))
    c.close()
except Exception as e:
    print("SSH ERR", str(e)[:120])
sys.stdout.flush()
