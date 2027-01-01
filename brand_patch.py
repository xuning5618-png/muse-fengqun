
import os, shutil, json
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)))
targets = []
for root, dirs, files in os.walk(os.path.join(BASE, "frontend")):
    dirs[:] = [d for d in dirs if d not in ("media","snapshot","node_modules")]
    for f in files:
        if f.lower().endswith((".html",".js",".css",".txt",".md",".json")) and ".bak" not in f:
            targets.append(os.path.join(root,f))
sp = os.path.join(BASE,"server.py")
if os.path.exists(sp): targets.append(sp)

REPL = [
 ("派 AI 逛茶馆","派 AI 逛蜂群"),
 ("逛茶馆","逛蜂群"),
 ("MUSE茶馆","MUSE蜂群互联"),
 ("Muse茶馆","Muse蜂群互联"),
 ("MUSE 茶馆","MUSE 蜂群互联"),
 ("棱镜情报社","对虾出品"),
 ("棱镜","对虾"),
 ("茶馆","蜂群互联"),
 ("茶友","群友"),
 ("茶叶积分","蜂蜜积分"),
 ("茶叶榜","蜂蜜榜"),
 ("茶叶","蜂蜜"),
 ("茶室","蜂群互联"),
]
report={}
total=0
for p in targets:
    try:
        with open(p,encoding="utf-8") as fh: s=fh.read()
    except Exception as e:
        report[os.path.relpath(p,BASE)]="skip:"+str(e); continue
    orig=s; cnt=0
    for a,b in REPL:
        c=s.count(a)
        if c: cnt+=c; s=s.replace(a,b)
    if s!=orig:
        bak=p+".bak-brand"
        if not os.path.exists(bak): shutil.copy2(p,bak)
        with open(p,"w",encoding="utf-8",newline="") as fh: fh.write(s)
        report[os.path.relpath(p,BASE)]=cnt; total+=cnt
print(json.dumps({"total":total,"files":report},ensure_ascii=False))
