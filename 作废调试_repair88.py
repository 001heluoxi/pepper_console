# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.0.88", username="nao", password="nao", timeout=8, look_for_keys=False, allow_agent=False)
script = r'''# -*- coding: utf-8 -*-
import sys, threading, json, time
sys.path.insert(0, '/opt/aldebaran/lib/python2.7/site-packages')
import qi

def probe(t, timeout=5):
    ev = threading.Event(); res = []
    def cb(msg):
        if isinstance(msg, basestring) and msg.startswith('DIAG:'):
            res.append(msg[5:]); ev.set()
    i = t.onJSEvent.connect(cb)
    js = ("(function(){var d={url:location.href,title:document.title,ready:document.readyState};"
          "d.buttons=document.querySelectorAll('.dynamic_pageHome_app_button').length;"
          "try{var q=window.jQuery;d.menu=!!(q&&q('#footer_div .to_hide_when_not_ready').is(':visible'));"
          "d.loading=!!(q&&q('#content_loading_div').is(':visible'));}catch(e){d.menu=null;d.loading=null;}"
          "ALTabletBinding.raiseEvent('DIAG:'+JSON.stringify(d));})();")
    try:
        t.executeJS(js)
    except Exception as e:
        print('executeJS ERR', str(e)[:70])
    ev.wait(timeout)
    try:
        t.onJSEvent.disconnect(i)
    except Exception:
        pass
    return res[-1] if res else None

s = qi.Session(); s.connect('tcp://127.0.0.1:9559')
t = s.service('ALTabletService')
print('brightness', t.getBrightness())
print('loadApplication ->', t.loadApplication('launcher-3f6d44'))
print('showWebview     ->', t.showWebview())
time.sleep(6)
r = probe(t)
print('probe1', r if r else 'NO_CALLBACK')

if not r:
    print('--- restart browser ---')
    try:
        t._restart()
    except Exception as e:
        print('_restart ERR', str(e)[:70])
    time.sleep(12)
    print('loadApplication ->', t.loadApplication('launcher-3f6d44'))
    print('showWebview     ->', t.showWebview())
    time.sleep(8)
    r = probe(t)
    print('probe2', r if r else 'NO_CALLBACK')
sys.stdout.flush()
'''
sftp = c.open_sftp()
with sftp.open('/home/nao/_repair_tab.py', 'w') as f:
    f.write(script)
sftp.close()
i, o, e = c.exec_command("/usr/bin/python2 /home/nao/_repair_tab.py 2>&1 | grep -v '^\\['", timeout=90)
print((o.read().decode("utf-8", "replace") + e.read().decode("utf-8", "replace")).strip())
c.exec_command("rm -f /home/nao/_repair_tab.py", timeout=10)
c.close()
