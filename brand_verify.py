
import subprocess, sys, os, time, urllib.request, json
BASE=os.path.dirname(os.path.abspath(__file__))
def fetch():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8787/",timeout=5) as r:
            return r.status, r.read().decode("utf-8","replace")
    except Exception as e:
        return None, str(e)
status, body = fetch()
started=False
proc=None
if status is None:
    env=dict(os.environ); env["PRISM_EXPOSE_OTP"]="1"
    proc=subprocess.Popen([sys.executable,"server.py","--port","8787"],cwd=BASE,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    started=True
    for _ in range(30):
        time.sleep(0.5)
        status, body = fetch()
        if status: break
print(json.dumps({"status":status,"started_by_verify":started,"has_teahouse":("茶馆" in body),"has_brand":("MUSE蜂群互联" in body),"has_duixia":("对虾出品" in body)},ensure_ascii=False))
if proc: proc.terminate()
