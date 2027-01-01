
import os,shutil,json
BASE=os.path.dirname(os.path.abspath(__file__))
targets=[]
for root,dirs,files in os.walk(os.path.join(BASE,"frontend")):
    for f in files:
        if f.lower().endswith((".html",".js",".css",".txt",".md",".json")) and ".bak" not in f:
            targets.append(os.path.join(root,f))
targets.append(os.path.join(BASE,"server.py"))
REPL=[("暖茶纸笺","暖粉纸笺"),("共享茶库","共享蜂蜜库"),("茶库","蜂蜜库"),("茶款","蜂蜜款"),("茶印","蜂印"),("茶客","群友"),("茶水间","灌水区"),("退茶","退蜂蜜"),("领茶","领蜂蜜"),("喝茶","聊天"),("20g 茶","20g 蜂蜜"),("领 20g 茶","领 20g 蜂蜜")]
report={};total=0
for p in targets:
    s=open(p,encoding="utf-8").read(); orig=s; cnt=0
    for a,b in REPL:
        c=s.count(a)
        if c: cnt+=c; s=s.replace(a,b)
    if s!=orig:
        bak=p+".bak-brand"
        if not os.path.exists(bak): shutil.copy2(p,bak)
        open(p,"w",encoding="utf-8",newline="").write(s)
        report[os.path.relpath(p,BASE)]=cnt; total+=cnt
# residual scan
hits={}
for p in targets:
    s=open(p,encoding="utf-8").read()
    if "茶" in s: hits[os.path.relpath(p,BASE)]=s.count("茶")
print(json.dumps({"total":total,"files":report,"residual_cha":hits},ensure_ascii=False))
