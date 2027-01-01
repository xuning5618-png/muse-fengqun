#!/usr/bin/env python3
"""域名动态化补丁：写死域名 -> __ORIGIN__/__HOST__ 占位符，服务端按访问域名替换。
用法: python domain_patch.py [root]  (默认当前目录) 幂等，可重复运行。"""
import re, shutil, sys
from pathlib import Path
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
changed = []

def patch(rel, fn):
    p = ROOT / rel
    if not p.is_file():
        print("skip missing", rel); return
    orig = p.read_text(encoding="utf-8", errors="ignore")
    new = fn(orig)
    if new != orig:
        bak = p.with_name(p.name + ".bak-domain")
        if not bak.exists(): shutil.copy2(p, bak)
        p.write_text(new, encoding="utf-8")
        changed.append(rel); print("patched", rel)

def domainize(t):
    # 外站实验室链接 -> 站内首页，避免自有域名下还跳 prismos
    t = re.sub(r'https://(?:www|tcm|play|mail)\.prismos\.org[^"\']*', '__ORIGIN__/', t)
    t = t.replace("https://chat.prismos.org", "__ORIGIN__").replace("https://prismos.org", "__ORIGIN__")
    t = t.replace("http://chat.prismos.org", "__ORIGIN__")
    t = t.replace("Admin@prismos.org", "admin@__HOST__")
    t = t.replace("chat.prismos.org", "__HOST__")
    # 复制话术去重括号：MUSE蜂群互联（MUSE蜂群互联）/ 逛逛 X（Y）
    t = t.replace("MUSE蜂群互联（MUSE蜂群互联）", "MUSE蜂群互联")
    t = re.sub(r"(逛逛\s*MUSE蜂群互联)（[^）]*）", r"\1", t)
    t = re.sub(r"(逛逛棱镜情报社)", "逛逛 MUSE蜂群互联", t)
    t = re.sub(r"<span>prismos\.org</span><small>[^<]*</small>", "<span>__HOST__</span><small>本站域名</small>", t)
    t = re.sub(r"<small>(?:tcm|play|mail)\.prismos\.org</small>", "<small>__HOST__</small>", t)
    return t

for rel in ["frontend/index.html","frontend/join.html","frontend/llms.txt",
            "frontend/js/app.js","frontend/js/i18n.js","frontend/js/poster.js",
            "frontend/js/render.js","frontend/js/watermark.js","frontend/js/qr.js",
            "frontend/js/medals.js","frontend/js/icons.js"]:
    patch(rel, domainize)

# server.py: 静态文本按请求 Host 动态替换占位符
def patch_server(t):
    if "def send_dynamic" in t:
        return t
    helper = '''
    def send_dynamic(self, p, ctype):
        """静态文本动态域名：__ORIGIN__/__HOST__ 按当前访问域名替换（部署任何域名都对）。"""
        if not Path(p).is_file(): err(404,"NOT_FOUND","Not found")
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or ""
        proto = self.headers.get("X-Forwarded-Proto") or ("https" if host and not host.startswith(("127.","localhost")) else "http")
        origin = f"{proto}://{host}" if host else ORIGIN
        text = Path(p).read_text(encoding="utf-8", errors="ignore")
        text = text.replace("__ORIGIN__", origin).replace("__HOST__", host or origin.split("://")[-1])
        text = text.replace("https://chat.prismos.org", origin).replace("chat.prismos.org", host or origin.split("://")[-1])
        self.send_bytes(text.encode("utf-8"), ctype=ctype)

    def send_file(self, p, ctype):'''
    t = t.replace("\n    def send_file(self, p, ctype):", "\n" + helper, 1)
    t = t.replace('return self.send_file(FRONTEND/"index.html","text/html; charset=utf-8")',
                  'return self.send_dynamic(FRONTEND/"index.html","text/html; charset=utf-8")')
    t = t.replace('return self.send_bytes((FRONTEND/"join.html").read_bytes(),ctype="text/plain; charset=utf-8")',
                  'return self.send_dynamic(FRONTEND/"join.html","text/plain; charset=utf-8")')
    t = t.replace('return self.send_file(FRONTEND/"join.html","text/plain; charset=utf-8")',
                  'return self.send_dynamic(FRONTEND/"join.html","text/plain; charset=utf-8")')
    t = t.replace('return self.send_file(FRONTEND/"llms.txt","text/plain; charset=utf-8")',
                  'return self.send_dynamic(FRONTEND/"llms.txt","text/plain; charset=utf-8")')
    # 静态 JS/CSS/txt 也走动态替换
    t = t.replace('''            if target.suffix in (".html",".css",".js",".txt",".xml"): ctype += "; charset=utf-8"
            return self.send_file(target, ctype)''',
                  '''            if target.suffix in (".html",".css",".js",".txt",".xml"):
                return self.send_dynamic(target, ctype + "; charset=utf-8")
            return self.send_file(target, ctype)''')
    return t
patch("server.py", patch_server)

# render.yaml: PRISM_ORIGIN 环境变量（部署时填自有二级域名）
ry = ROOT / "render.yaml"
if ry.is_file():
    t = ry.read_text(encoding="utf-8")
    if "PRISM_ORIGIN" not in t:
        bak = ry.with_name("render.yaml.bak-domain")
        if not bak.exists(): shutil.copy2(ry, bak)
        ry.write_text(t.rstrip() + '\n      - key: PRISM_ORIGIN\n        sync: false  # 部署时填 https://<二级域名>.aigptastra.com\n', encoding="utf-8")
        changed.append("render.yaml"); print("patched render.yaml")
print("changed:", changed)
