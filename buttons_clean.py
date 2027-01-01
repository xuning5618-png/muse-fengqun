import sys,os,urllib.request;sys.stdout.reconfigure(encoding="utf-8",errors="replace")
R=r"D:\MUSE\prismos-recovery"
for f in ["buttons_scan.py","buttons_grep.py","buttons_dbscan.py","buttons_check.py","buttons_fix2.py"]:
    try:os.remove(os.path.join(R,f))
    except:pass
try:
    t=urllib.request.urlopen("http://127.0.0.1:8787/",timeout=5).read().decode("utf-8","ignore")
    print("live8787",len(t),"蜂群互联" in t,"茶馆" in t)
except Exception as e:print("live8787 err",e)
