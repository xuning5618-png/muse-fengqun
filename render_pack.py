
import os, zipfile, hashlib, base64, shutil, pathlib
root = pathlib.Path(r"D:\MUSE\prismos-recovery")
out = pathlib.Path(r"D:\MUSE\muse-fengqun-render.zip")
# render.yaml 修正
ry = root/"render.yaml"
if ry.exists(): shutil.copy(ry, str(ry)+".bak-renderpkg")
ry.write_text("""services:
  - type: web
    name: muse-fengqun
    runtime: python
    plan: free
    buildCommand: "echo no build needed"
    startCommand: "python3 server.py"
    healthCheckPath: /api/health
    envVars:
      - key: PYTHON_VERSION
        value: "3.12.7"
      - key: PRISM_ORIGIN
        value: "https://muse.aigptastra.com"
""", encoding="utf-8")
(root/"requirements.txt").write_text("# 无第三方依赖：仅 Python 标准库 (http.server + sqlite3)\n", encoding="utf-8")
(root/".gitignore").write_text("data/\n__pycache__/\n*.bak*\n*.db\n*.db-*\n.env\n", encoding="utf-8")
exclude_dirs={"data","__pycache__",".git"}
count=0; total=0
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in sorted(root.rglob("*")):
        if p.is_dir(): continue
        rel=p.relative_to(root)
        if any(part in exclude_dirs for part in rel.parts): continue
        name=p.name
        if ".bak" in name or name.endswith((".db",".db-wal",".db-shm",".pyc")): continue
        if "snapshot" in rel.parts and "media" in rel.parts: continue
        z.write(p, "muse-fengqun/"+rel.as_posix()); count+=1; total+=p.stat().st_size
data=out.read_bytes()
print("files",count,"raw",total,"zip",len(data),"sha256",hashlib.sha256(data).hexdigest())
# 分块 base64 供传回，每块 60KB 原始
parts=pathlib.Path(r"D:\MUSE\render-pkg-parts"); parts.mkdir(exist_ok=True)
for old in parts.glob("part-*.txt"): old.unlink()
n=0
for i in range(0,len(data),60000):
    (parts/f"part-{n:03d}.txt").write_text(base64.b64encode(data[i:i+60000]).decode())
    n+=1
print("parts",n)
# 校验关键文件在包内
with zipfile.ZipFile(out) as z:
    names=z.namelist()
    for k in ["muse-fengqun/server.py","muse-fengqun/render.yaml","muse-fengqun/frontend/index.html","muse-fengqun/schema.sql"]:
        print(k, k in names)
    print("has_db", any(x.endswith(".db") for x in names), "has_bak", any(".bak" in x for x in names))
