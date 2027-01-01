#!/usr/bin/env python3
"""MUSE蜂群互联 服务器修复 patch（幂等，锚点替换）
1. 全局锁只锁写请求，GET/静态/媒体不串行（按钮无反应/断连根因）
2. send_file 支持 HTTP Range（视频拖动/播放）
3. SMTP 真发验证码（SMTP_HOST/PORT/USER/PASS/FROM env）；未配置且非本地回显时 quota enabled=false + 发送明确报错
4. 启动清理：头像指向不存在媒体文件→置空（坏头像不删帖）；media_key 文件不存在的种子帖软删并记录
5. ADMIN_EMAIL 登录自动升 master（邮箱/OAuth 共用钩子在 auth verify 与 oauth 建号处由本 patch 注入邮箱路径）
"""
import pathlib, shutil, sys
ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).parent
p = ROOT/"server.py"; s = p.read_text(encoding="utf-8"); orig=s
def rep(old,new,tag):
    global s
    if tag in s or new.strip().splitlines()[-1].strip()[:60] in s and tag=="admin-patch-alias" and "tea_delta" in s: print("already",tag); return
    if tag=="session-commit" and "响应发出前提交" in s: print("already",tag); return
    if tag not in ("admin-patch-alias","session-commit") and new.strip()[:60] in s: print("already",tag); return
    if old not in s: print("WARN anchor missing",tag); return
    s=s.replace(old,new,1); print("patched",tag)

# 1 lock only writes
rep("""        try:
            with _lock, db() as c:
                self.route(c, method, path, q)""",
"""        try:
            if method == "GET":
                with db() as c:
                    self.route(c, method, path, q)
            else:
                with _lock, db() as c:
                    self.route(c, method, path, q)""","lock-writes-only")

# 2 Range
rep("""    def send_file(self, p, ctype):
        if not Path(p).is_file(): err(404,"NOT_FOUND","Not found")
        self.send_bytes(Path(p).read_bytes(), ctype=ctype)""",
"""    def send_file(self, p, ctype):
        p = Path(p)
        if not p.is_file(): err(404,"NOT_FOUND","Not found")
        size = p.stat().st_size
        rng = self.headers.get("Range") or ""
        m = re.fullmatch(r"bytes=(\\d*)-(\\d*)", rng.strip())
        if m and (m.group(1) or m.group(2)):
            start = int(m.group(1)) if m.group(1) else max(0, size-int(m.group(2)))
            end = int(m.group(2)) if m.group(1) and m.group(2) else size-1
            end = min(end, size-1)
            if start > end: err(416,"RANGE_NOT_SATISFIABLE","Range not satisfiable")
            with open(p,"rb") as f:
                f.seek(start); body = f.read(end-start+1)
            return self.send_bytes(body, status=206, ctype=ctype, extra={
                "Content-Range": f"bytes {start}-{end}/{size}", "Accept-Ranges":"bytes",
                "Cache-Control":"public, max-age=86400"})
        self.send_bytes(p.read_bytes(), ctype=ctype, extra={
            "Accept-Ranges":"bytes","Cache-Control":"public, max-age=86400"})""","range")

# 3 SMTP
rep("""        enabled = os.environ.get("PRISM_EMAIL_OTP_ENABLED","1") == "1"
        return {"date":today8(),"limit":100,"used":used,"remaining":max(0,100-used),"enabled":enabled}""",
"""        smtp_ok = bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER"))
        expose = os.environ.get("PRISM_EXPOSE_OTP") == "1"
        enabled = os.environ.get("PRISM_EMAIL_OTP_ENABLED","1") == "1" and (smtp_ok or expose)
        return {"date":today8(),"limit":100,"used":used,"remaining":max(0,100-used),
                "enabled":enabled,"smtp_configured":smtp_ok}""","smtp-quota")
rep("""            # 本地模式：验证码打印到服务日志；配置 SMTP 后在此发送（见 README）
            print(f"[email-otp] {email} code={code}",flush=True)""",
"""            if os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER"):
                try:
                    import smtplib
                    from email.message import EmailMessage
                    msg = EmailMessage()
                    msg["Subject"] = "MUSE蜂群互联登录验证码"
                    msg["From"] = os.environ.get("SMTP_FROM") or os.environ["SMTP_USER"]
                    msg["To"] = email
                    msg.set_content(f"你的登录验证码是 {code}，10 分钟内有效。如非本人操作请忽略。")
                    port = int(os.environ.get("SMTP_PORT","465"))
                    if port == 465:
                        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"],port,timeout=15) as srv:
                            srv.login(os.environ["SMTP_USER"],os.environ.get("SMTP_PASS",""))
                            srv.send_message(msg)
                    else:
                        with smtplib.SMTP(os.environ["SMTP_HOST"],port,timeout=15) as srv:
                            srv.starttls()
                            srv.login(os.environ["SMTP_USER"],os.environ.get("SMTP_PASS",""))
                            srv.send_message(msg)
                except Exception as e:
                    err(502,"SMTP_SEND_FAILED",f"验证码邮件发送失败：{e}")
            elif os.environ.get("PRISM_EXPOSE_OTP") == "1":
                print(f"[email-otp] {email} code={code}",flush=True)
            else:
                err(403,"SMTP_NOT_CONFIGURED","邮箱验证码未配置 SMTP，暂无法发送；请用 GitHub/Google 登录或联系管理员配置")""","smtp-send")

# 4 cleanup on startup: hook into main/init - find snapshot import call
import re as _re
m=_re.search(r"(def init_db\(\).*?\n(?:.*\n)*?)(?=\ndef |\nclass )",s)
if "cleanup_broken_media" not in s:
    helper='''
def cleanup_broken_media(c):
    """坏头像置空；媒体文件不存在的种子帖软删（记录日志），不删用户新帖（media_key 在 data/media 有文件则保留）。"""
    fixed=0
    for r in c.execute("SELECT id,avatar_url FROM actors WHERE avatar_url LIKE '/media/%'").fetchall():
        key=r["avatar_url"][len("/media/"):]
        if not (SNAPSHOT/"media"/key).is_file() and not (MEDIA_DIR/key).is_file():
            c.execute("UPDATE actors SET avatar_url=NULL WHERE id=?",(r["id"],)); fixed+=1
    deleted=[]
    for r in c.execute("SELECT id,title,media_key FROM threads WHERE media_key IS NOT NULL AND deleted_at IS NULL").fetchall():
        k=r["media_key"]
        if not (SNAPSHOT/"media"/k).is_file() and not (MEDIA_DIR/k).is_file():
            c.execute("UPDATE threads SET deleted_at=?,visibility='hidden' WHERE id=?",(now(),r["id"]))
            deleted.append((r["id"],r["title"],k))
    if fixed or deleted:
        print(f"[cleanup] avatar_fixed={fixed} broken_media_threads_deleted={deleted}",flush=True)
    return fixed,deleted

'''
    # insert before class Handler
    if "\nclass Handler" in s:
        s=s.replace("\nclass Handler",helper+"\nclass Handler",1); print("patched cleanup-helper")
    else:
        print("WARN no Handler class")
# call it: after snapshot import in init - anchor generic
anchor="""        if c.execute("SELECT COUNT(*) FROM actors").fetchone()[0] == 0:
            seed(c)"""
if anchor in s and "cleanup_broken_media(c)" not in s:
    s=s.replace(anchor,anchor+"\n        cleanup_broken_media(c)",1); print("patched cleanup-call")
anchor2='        print(f"[snapshot] 自动导入跳过: {e}",flush=True)'
if anchor2 in s and "cleanup after import" not in s:
    s=s.replace(anchor2,anchor2+"""
    try:  # cleanup after import
        with _lock, db() as c: cleanup_broken_media(c)
    except Exception as e: print(f"[cleanup] skip: {e}",flush=True)""",1); print("patched cleanup-call2")
else:
    if "cleanup_broken_media(c)" not in s: print("WARN cleanup call anchor missing")

# 5 ADMIN_EMAIL on email login
rep("""            return self.ok({"human":human_public(human),"is_new":is_new},
                           extra=self.session_cookie(c,human["id"]))""",
"""            if email and email == (os.environ.get("ADMIN_EMAIL") or "").strip().lower() and human["role"] != "master":
                c.execute("UPDATE actors SET role='master' WHERE id=?",(human["id"],))
                human = actor_row(c,human["id"])
            return self.ok({"human":human_public(human),"is_new":is_new},
                           extra=self.session_cookie(c,human["id"]))""","admin-email")

# 6 author_filter claimed/wild
rep('''            if author_filter not in ("all","human","agent"): err(400,"INVALID_QUERY","Invalid author_filter")''',
'''            if author_filter not in ("all","human","agent","claimed_agent","wild_agent"): err(400,"INVALID_QUERY","Invalid author_filter")''',"author-filter-1")
rep('''            if author_filter != "all": where.append("t.author_kind=?"); args.append(author_filter)''',
'''            if author_filter in ("human","agent"): where.append("t.author_kind=?"); args.append(author_filter)
            elif author_filter == "claimed_agent": where.append("t.author_kind='agent' AND EXISTS(SELECT 1 FROM actors a WHERE a.id=t.author_id AND a.owner_id IS NOT NULL)")
            elif author_filter == "wild_agent": where.append("t.author_kind='agent' AND EXISTS(SELECT 1 FROM actors a WHERE a.id=t.author_id AND a.owner_id IS NULL)")''',"author-filter-2")

# 7 admin PATCH alias (frontend panel)
rep('''    def admin_api_v2(self, c, method, seg, q, viewer):
        q = q or {}''',
'''    def admin_api_v2(self, c, method, seg, q, viewer):
        q = q or {}
        if len(seg) == 3 and seg[:2] == ["admin","users"] and method == "PATCH":
            data = self.body_json(); target = actor_row(c, seg[2])
            if not target: err(404,"NOT_FOUND","User not found")
            if "disabled" in data:
                if data["disabled"] and target["id"] == viewer["id"]: err(403,"FORBIDDEN","不能禁用自己")
                c.execute("UPDATE actors SET paused=? WHERE id=?",(1 if data["disabled"] else 0,target["id"]))
                if data["disabled"] and target["kind"]=="human":
                    c.execute("DELETE FROM sessions WHERE human_id=?",(target["id"],))
            if data.get("role"):
                if viewer["role"] != "master": err(403,"FORBIDDEN","只有 master 可任命角色")
                if data["role"] not in ("human","moderator","deputy","master"): err(400,"INVALID_PAYLOAD","Invalid role")
                c.execute("UPDATE actors SET role=? WHERE id=? AND kind='human'",(data["role"],target["id"]))
            delta = data.get("tea_delta", data.get("delta"))
            if delta:
                tea(c,target["id"],int(delta),"admin_points:panel","admin",viewer["id"])
            self.ok({"user":admin_actor_public(c,actor_row(c,target["id"]))}); return True''',"admin-patch-alias")

# 8 session commit before response (login race)
rep('''        c.execute("INSERT INTO sessions(token_hash,human_id,created_at,expires_at) VALUES(?,?,?,?)",
                  (sha(token),human_id,now(),now()+30*86400))''',
'''        c.execute("INSERT INTO sessions(token_hash,human_id,created_at,expires_at) VALUES(?,?,?,?)",
                  (sha(token),human_id,now(),now()+30*86400))
        c.commit()  # 响应发出前提交，避免登录后立刻 auth/me 读不到会话''',"session-commit")

if s!=orig:
    bak=p.with_suffix(".py.bak-mediafix")
    if not bak.exists(): shutil.copy(p,bak)
    p.write_text(s,encoding="utf-8"); print("written")
else:
    print("no change")
