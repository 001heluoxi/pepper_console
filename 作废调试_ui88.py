# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
script = r'''# -*- coding: utf-8 -*-
import sys, threading, json, time
sys.path.insert(0, '/opt/aldebaran/lib/python2.7/site-packages')
import qi
s = qi.Session(); s.connect('tcp://127.0.0.1:9559')
t = s.service('ALTabletService')
for name in ('getBrightness','getWifiStatus','version'):
    try:
        print(name, '=', getattr(t, name)())
    except Exception as e:
        print(name, 'ERR', str(e)[:60])
ev = threading.Event(); res = []
def cb(msg):
    if isinstance(msg, basestring) and msg.startswith('DIAG:'):
        res.append(msg[5:]); ev.set()
i = t.onJSEvent.connect(cb)
js = ("(function(){var d={url:location.href,title:document.title,ready:document.readyState};"
      "d.buttons=document.querySelectorAll('.dynamic_pageHome_app_button').length;"
      "try{d.text=(document.body?document.body.innerText:'').replace(/\\s+/g,' ').slice(0,140);}catch(e){d.text='ERR';}"
      "ALTabletBinding.raiseEvent('DIAG:'+JSON.stringify(d));})();")
try:
    t.executeJS(js)
except Exception as e:
    print('executeJS ERR', str(e)[:80])
ev.wait(6)
print('JS_RESULT', res[-1] if res else 'NO_CALLBACK')
try:
    t.onJSEvent.disconnect(i)
except Exception:
    pass
sys.stdout.flush()
'''
sftp = c.open_sftp()
with sftp.open('/home/nao/_ui_diag.py', 'w') as f:
    f.write(script)
sftp.close()
i, o, e = c.exec_command("/usr/bin/python2 /home/nao/_ui_diag.py 2>&1 | grep -v '^\\['", timeout=40)
print((o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip())
c.exec_command("rm -f /home/nao/_ui_diag.py", timeout=10)
c.close()
