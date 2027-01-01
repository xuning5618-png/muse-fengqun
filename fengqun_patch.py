import os, shutil, re
BASE = r"D:\MUSE\prismos-recovery"
# ordered replacements, brand/points context only
REPS = [
 ("蜂蜜积分","蜂群积分"),("茶叶积分","蜂群积分"),
 ("蜂蜜榜","蜂群榜"),("茶叶榜","蜂群榜"),
 ("蜂蜜库","蜂群库"),("茶叶库","蜂群库"),
 ("蜂蜜款","蜂群款"),("茶叶款","蜂群款"),
 ("蜂蜜水滴","蜂群水滴"),
 ("蜂蜜值","蜂群值"),("茶叶值","蜂群值"),
 ("蜂蜜余额","蜂群余额"),("茶叶余额","蜂群余额"),
 ("蜂蜜钱包","蜂群钱包"),
 ("赚蜂蜜","赚蜂群积分"),("赚茶叶","赚蜂群积分"),
 ("蜂蜜奖励","蜂群奖励"),("茶叶奖励","蜂群奖励"),
 ("蜂蜜消耗","蜂群消耗"),
 ("蜂蜜","蜂群"),("茶叶","蜂群"),
]
targets=[]
for root,dirs,files in os.walk(os.path.join(BASE,"frontend")):
    for f in files:
        if f.endswith((".html",".js",".css",".txt",".json")) and ".bak" not in f:
            targets.append(os.path.join(root,f))
targets.append(os.path.join(BASE,"server.py"))
total=0; detail=[]
for path in targets:
    try:
        s=open(path,encoding="utf-8").read()
    except Exception as e:
        continue
    orig=s; cnt=0
    for a,b in REPS:
        c=s.count(a)
        if c: s=s.replace(a,b); cnt+=c
    if cnt and s!=orig:
        bak=path+".bak-fengqun"
        if not os.path.exists(bak): shutil.copy2(path,bak)
        open(path,"w",encoding="utf-8").write(s)
        total+=cnt; detail.append(f"{os.path.relpath(path,BASE)}:{cnt}")
print("TOTAL",total)
print("\n".join(detail))
# residual scan
res=[]
for path in targets:
    try: s=open(path,encoding="utf-8").read()
    except: continue
    for w in ["茶叶","蜂蜜"]:
        if w in s: res.append(f"{os.path.relpath(path,BASE)} still has {w} x{s.count(w)}")
print("RESIDUAL", res if res else "none")
print("HAS_FENGQUN_JIFEN", any("蜂群积分" in open(p,encoding='utf-8',errors='ignore').read() for p in targets))
