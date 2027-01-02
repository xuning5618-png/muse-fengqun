
import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import os, re, shutil, json
root=r"D:\MUSE\prismos-recovery"
# (old,new) ordered; station name only, Muse product refs untouched
repls=[
 ("MUSE蜂群互联","蜂群互联"),
 ("MUSE 蜂群互联","蜂群互联"),
 ("蜂道九序</em> × MUSE 互联","蜂道九序</em> × 蜂群互联"),
 ("'MUSE 互联'","'蜂群互联'"),
 ("MUSE Fengqun","Fengqun"),
 ("MUSE Swarm","Fengqun"),
]
targets=["server.py","schema.sql","README.md",os.path.join("tests","smoke_test.py")]
for dp,dns,fns in os.walk(os.path.join(root,"frontend")):
    for fn in fns:
        if os.path.splitext(fn)[1].lower() in (".html",".js",".css",".txt",".xml"):
            targets.append(os.path.relpath(os.path.join(dp,fn),root))
report={}
for rel in targets:
    p=os.path.join(root,rel)
    t=open(p,encoding="utf-8").read()
    orig=t; counts={}
    for old,new in repls:
        c=t.count(old)
        if c: counts[old]=c; t=t.replace(old,new)
    if t!=orig:
        bak=p+".bak-rename"
        if not os.path.exists(bak): shutil.copy2(p,bak)
        open(p,"w",encoding="utf-8",newline="").write(t)
        report[rel]=counts
print(json.dumps(report,ensure_ascii=False,indent=1))
print("files changed:",len(report))
