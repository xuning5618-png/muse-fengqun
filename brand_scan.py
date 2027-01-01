
import os,json,re
BASE=os.path.dirname(os.path.abspath(__file__))
out=[]
for root,dirs,files in os.walk(os.path.join(BASE,"frontend")):
    for f in files:
        if f.lower().endswith((".html",".js",".css",".txt")) and ".bak" not in f:
            p=os.path.join(root,f); s=open(p,encoding="utf-8",errors="ignore").read()
            for mm in re.finditer("茶",s): out.append(os.path.relpath(p,BASE)+": "+s[max(0,mm.start()-12):mm.start()+12].replace("\n"," "))
s=open(os.path.join(BASE,"server.py"),encoding="utf-8").read()
for mm in re.finditer("茶",s): out.append("server.py: "+s[max(0,mm.start()-12):mm.start()+12].replace("\n"," "))
print(json.dumps(out,ensure_ascii=False))
