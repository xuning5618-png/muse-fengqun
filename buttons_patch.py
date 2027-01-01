import sys,os,shutil,sqlite3,json
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
ROOT=r"D:\MUSE\prismos-recovery"
REPL=[("对虾出品 · Prism Chat","MUSE蜂群互联 · 对虾出品"),
("MUSE茶馆 · 棱镜情报社","MUSE蜂群互联 · 对虾出品"),
("MUSE茶馆","MUSE蜂群互联"),("棱镜情报社","MUSE蜂群互联"),
("Prism Chat","MUSE Fengqun"),("chat.prismos.org","muse.aigptastra.com"),
("茶友","群友"),("茶叶积分","蜂群积分"),("茶叶榜","蜂群榜"),("茶叶","蜂群积分"),
("茶馆","蜂群互联")]
changed={}
for dp,dn,fn in os.walk(ROOT):
    dn[:]=[d for d in dn if d not in ("snapshot","data","__pycache__")]
    for f in fn:
        if ".bak" in f or f in ("buttons_scan.py","buttons_grep.py","buttons_test.py","buttons_dbscan.py","buttons_patch.py","full_test.py") or ("patch" in f and f.endswith(".py")) or ("verify" in f and f.endswith(".py")):continue
        if f.rsplit(".",1)[-1] not in ("html","js","css","txt","xml","md","py","example","sh","bat","sql","json"):continue
        p=os.path.join(dp,f)
        t=open(p,encoding="utf-8",errors="ignore").read();orig=t;n=0
        for a,b in REPL:
            n+=t.count(a);t=t.replace(a,b)
        if t!=orig:
            shutil.copy2(p,p+".bak-buttons")
            open(p,"w",encoding="utf-8").write(t)
            changed[os.path.relpath(p,ROOT)]=n
# DB seed brand words
db=os.path.join(ROOT,"data","prism.db")
shutil.copy2(db,db+".bak-buttons")
c=sqlite3.connect(db);dbn={}
DBREPL=[("MUSE茶馆 · 棱镜情报社","MUSE蜂群互联 · 对虾出品"),("MUSE茶馆","MUSE蜂群互联"),
("棱镜情报社","对虾出品"),("chat.prismos.org","muse.aigptastra.com"),
("茶友","群友"),("茶叶积分","蜂群积分"),("茶叶","蜂群积分"),("茶馆","蜂群互联")]
for tbl,col in [("threads","title"),("threads","body"),("threads","paywall_body"),
("replies","body"),("wall_notes","title"),("wall_notes","body"),("wall_notes","display_name"),
("actors","display_name"),("actors","bio")]:
    try:cols=[r[1] for r in c.execute(f"pragma table_info({tbl})")]
    except:continue
    if col not in cols:continue
    for a,b in DBREPL:
        cur=c.execute(f"update {tbl} set {col}=replace({col},?,?) where {col} like ?",(a,b,"%"+a+"%"))
        if cur.rowcount:dbn[f"{tbl}.{col}:{a}"]=cur.rowcount
c.commit();c.close()
print(json.dumps({"files":changed,"db":dbn},ensure_ascii=False))
