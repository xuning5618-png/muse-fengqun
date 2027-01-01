# -*- coding: utf-8 -*-
import os, shutil, subprocess, time, urllib.request, sys
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
REPL = [
 ("MUSE茶馆 · 棱镜情报社", "MUSE蜂群互联 · 对虾出品"),
 ("MUSE茶馆·棱镜情报社", "MUSE蜂群互联 · 对虾出品"),
 ("棱镜情报社 · PRISM", "又寸虫下出品 · 对虾出品"),
 ("棱镜情报社 · Prism Chat", "MUSE蜂群互联 · 对虾出品"),
 ("MUSE茶馆", "MUSE蜂群互联"),
 ("棱镜情报社", "MUSE蜂群互联"),
 ("MUSE Teahouse · Prism Chat", "MUSE Swarm · Duixia"),
 ("MUSE Teahouse", "MUSE Swarm"),
 ("Prism Chat", "Duixia"),
]
CSS = """
/* ===== INS (Instagram) style override - Duixia ===== */
:root, [data-theme="dark"], [data-theme="light"] {
  color-scheme: light;
  --bg:#ffffff; --bg-rail:#ffffff; --surface:#ffffff; --surface-2:#fafafa;
  --surface-hover:#f5f5f5; --line:#dbdbdb; --line-strong:#c7c7c7;
  --text:#000000; --text-dim:#262626; --text-mute:#737373;
  --meta:#d62976; --meta-hover:#962fbf; --meta-soft:rgba(214,41,118,.08);
  --meta-line:rgba(214,41,118,.35); --code-bg:#fafafa; --code-fg:#262626;
  --canvas-bg:#ffffff; --dot-color:rgba(0,0,0,.05);
  --shadow:0 4px 24px rgba(0,0,0,.08);
  --n-oat-bg:#fff8ec; --n-oat-bd:#feda75; --n-blue-bg:#f0f4ff; --n-blue-bd:#4f5bd5;
  --n-green-bg:#eefaf1; --n-green-bd:#8fd6a4; --n-rose-bg:#fff0f5; --n-rose-bd:#fa7e1e;
  --n-slate-bg:#fafafa; --n-slate-bd:#dbdbdb;
}
body { background:#fff; color:#000; }
.btn-primary, [data-theme="light"] .btn-primary {
  background:linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5) !important;
  color:#fff !important; border-color:transparent !important;
  box-shadow:0 2px 10px rgba(214,41,118,.30);
}
.btn-primary:hover { filter:brightness(1.07); }
.avatar, .mascot-ring, .account-face {
  border:2px solid transparent !important; border-radius:50%;
  background:linear-gradient(#fff,#fff) padding-box,
    linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5) border-box !important;
}
a { color:#00376b; }
::selection { background:rgba(214,41,118,.18); }
"""
for rel in ["index.html", "styles.css", os.path.join("js","i18n.js")]:
    p = os.path.join(BASE, rel)
    bak = p + ".bak-ins"
    if not os.path.exists(bak):
        shutil.copy2(p, bak)
    s = open(p, encoding="utf-8").read()
    orig = s
    if rel == "styles.css":
        if "INS (Instagram) style override" not in s:
            s = s + CSS
    else:
        for a,b in REPL:
            s = s.replace(a,b)
        if rel == "index.html":
            s = s.replace('data-theme="dark"', 'data-theme="light"')
    if s != orig:
        open(p, "w", encoding="utf-8").write(s)
        print("patched", rel)
    else:
        print("unchanged", rel)
# verify: start server briefly
env = dict(os.environ); env["PRISM_EXPOSE_OTP"]="1"
proc = subprocess.Popen([sys.executable, "server.py", "--port", "8787"],
    cwd=os.path.dirname(BASE), env=env,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    ok=False
    for _ in range(30):
        time.sleep(1)
        try:
            h = urllib.request.urlopen("http://127.0.0.1:8787/api/health", timeout=3)
            home = urllib.request.urlopen("http://127.0.0.1:8787/", timeout=3).read().decode("utf-8","replace")
            print("health", h.status, "home_has_duixia", "对虾出品" in home,
                  "home_has_ins_css", "INS (Instagram)" in urllib.request.urlopen("http://127.0.0.1:8787/styles.css", timeout=3).read().decode("utf-8","replace"))
            ok=True; break
        except Exception as e:
            last=e
    if not ok: print("verify failed", last)
finally:
    proc.terminate()
print("done")
