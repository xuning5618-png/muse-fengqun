#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_oauth_admin.py — 给 server.py 打 OAuth 回调 + 管理员后台后端补丁。

用法:
    python3 patch_oauth_admin.py [path/to/server.py] [--check]
    # 不带路径时默认打补丁脚本同目录下的 server.py；--check 只校验锚点不写文件。

特性:
    - 锚点替换（精确字符串优先，个别锚点带正则兜底，适配域名/文案改版后的副本）
    - 幂等: 检测到标记 OAUTH_ADMIN_PATCH_V1 直接退出，不重复打、不覆盖备份
    - 备份: 首次打补丁前把原文件复制为 server.py.bak-oauthadmin（已存在则不覆盖）
    - 原子: 全部锚点在内存里替换并 compile() 校验通过后才写回；任一锚点缺失
      则整体放弃、不写文件，并列出缺失锚点名。

打补丁后新增/变更的接口:
    OAuth:
        GET /api/auth/oauth/{github|google}           跳授权页（带签名 state cookie）
        GET /api/auth/oauth/{github|google}/callback  换 token、拉 userinfo、建/找 human、
                                                       发 session cookie 后跳 /?oauth=ok
        未配置密钥 -> 302 /?oauth=not_configured&provider=<provider>
        失败       -> 302 /?oauth=error&provider=<provider>&msg=<原因>
    Admin（均需登录且 role in master/deputy/moderator，原 pins/roles/moderate 不变）:
        GET    /api/admin/stats
        GET    /api/admin/users?q=&kind=human|agent&limit=&offset=
        GET    /api/admin/users/:id
        POST   /api/admin/users/:id/disable|enable   paused 字段；人类禁用后 session 被拒
        POST   /api/admin/users/:id/role             仅 master，role 可为 human/moderator/deputy/master
        POST   /api/admin/users/:id/points           {delta, reason}，走 tea() 入账/欠款/ledger
        GET    /api/admin/threads?q=&board=&include_deleted=1&limit=&offset=
        DELETE /api/admin/threads/:id                软删 deleted_at（幂等）
        DELETE /api/admin/replies/:id                软删 deleted_at 并修正 reply_count（幂等）

环境变量（任一命名即可，前者优先）:
    GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET
        或 PRISM_OAUTH_GITHUB_CLIENT_ID / PRISM_OAUTH_GITHUB_CLIENT_SECRET
    GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET
        或 PRISM_OAUTH_GOOGLE_CLIENT_ID / PRISM_OAUTH_GOOGLE_CLIENT_SECRET
    ADMIN_EMAIL            管理员邮箱（逗号分隔可多个；或 PRISM_ADMIN_EMAIL）。
                           该邮箱 OAuth 登录时自动 role=master。
    PRISM_ORIGIN           对外 origin，决定 OAuth redirect_uri，必须与在
                           GitHub/Google 后台登记的回调地址一致:
                             <PRISM_ORIGIN>/api/auth/oauth/github/callback
                             <PRISM_ORIGIN>/api/auth/oauth/google/callback
    OAUTH_STATE_SECRET     可选。state 签名密钥（或 PRISM_OAUTH_STATE_SECRET /
                           SESSION_SECRET）。不设则进程内随机生成：重启后进行中的
                           登录 state 失效（10 分钟有效期），多实例部署必须设置。
    PRISM_OAUTH_<PROVIDER>_<AUTHORIZE|TOKEN|USER|EMAILS>_URL
                           可选端点覆盖，仅供本地 stub 测试/自建代理，生产勿设。
"""
import os
import re
import shutil
import sys
from pathlib import Path

MARKER = "OAUTH_ADMIN_PATCH_V1"

# ---------------------------------------------------------------------------
# 注入 server.py 的代码块（模块级 helper / Handler 方法）
# ---------------------------------------------------------------------------

HELPERS_BLOCK = r'''
# ==== OAUTH_ADMIN_PATCH_V1: OAuth + 管理员后台 helper (patch_oauth_admin.py) ====
_OAUTH_STATE_SECRET = None
OAUTH_ENDPOINTS = {
  "github": {"authorize":"https://github.com/login/oauth/authorize",
             "token":"https://github.com/login/oauth/access_token",
             "user":"https://api.github.com/user",
             "emails":"https://api.github.com/user/emails",
             "scope":"read:user user:email"},
  "google": {"authorize":"https://accounts.google.com/o/oauth2/v2/auth",
             "token":"https://oauth2.googleapis.com/token",
             "user":"https://openidconnect.googleapis.com/v1/userinfo",
             "scope":"openid email profile"},
}

def _env_first(*names):
    for n in names:
        v = os.environ.get(n)
        if v and v.strip(): return v.strip()
    return None

def oauth_config(provider):
    """同时支持 GITHUB_CLIENT_ID/SECRET、GOOGLE_* 与旧 PRISM_OAUTH_* 命名。"""
    p = provider.upper()
    return (_env_first(f"{p}_CLIENT_ID", f"PRISM_OAUTH_{p}_CLIENT_ID"),
            _env_first(f"{p}_CLIENT_SECRET", f"PRISM_OAUTH_{p}_CLIENT_SECRET"))

def oauth_endpoint(provider, kind):
    override = _env_first(f"PRISM_OAUTH_{provider.upper()}_{kind.upper()}_URL")
    return override or OAUTH_ENDPOINTS[provider][kind]

def admin_emails():
    raw = _env_first("ADMIN_EMAIL", "PRISM_ADMIN_EMAIL") or ""
    return {x.strip().lower() for x in re.split(r"[,;]", raw) if x.strip()}

def _oauth_secret():
    global _OAUTH_STATE_SECRET
    v = _env_first("OAUTH_STATE_SECRET", "PRISM_OAUTH_STATE_SECRET",
                   "SESSION_SECRET", "PRISM_SESSION_SECRET")
    if v: return v.encode()
    if _OAUTH_STATE_SECRET is None:
        _OAUTH_STATE_SECRET = secrets.token_hex(32).encode()
    return _OAUTH_STATE_SECRET

def oauth_state_make(provider):
    """签名 state: base64url({provider,exp,nonce}).hmac；同时写入 HttpOnly cookie。"""
    payload = base64.urlsafe_b64encode(json.dumps(
        {"p":provider,"exp":now()+600,"n":secrets.token_urlsafe(18)}).encode()
        ).decode().rstrip("=")
    sig = hmac.new(_oauth_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return payload + "." + sig

def oauth_state_verify(provider, state, cookie):
    if not state or not cookie or not hmac.compare_digest(state, cookie):
        return False
    try:
        payload, sig = state.rsplit(".", 1)
        expect = hmac.new(_oauth_secret(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expect): return False
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return data.get("p") == provider and int(data.get("exp") or 0) > now()
    except Exception:
        return False

def _oauth_http_json(url, form=None, token=None):
    """urllib 请求 JSON（超时 10s）。form 非空走 POST 表单，否则 GET。"""
    headers = {"Accept":"application/json","User-Agent":"PrismChat-OAuth/1.0"}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token: headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="POST" if form is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try: body = e.read().decode("utf-8", "replace")[:200]
        except Exception: body = ""
        raise RuntimeError(f"oauth_http_{e.code}:{body}")
    except Exception as e:
        raise RuntimeError(f"oauth_network:{type(e).__name__}")
    if not raw: return {}
    try:
        return json.loads(raw)
    except Exception:
        parsed = {k:v[0] for k, v in urllib.parse.parse_qs(raw).items()}
        if parsed: return parsed
        raise RuntimeError("oauth_bad_response")

def oauth_exchange(provider, code, redirect_uri):
    cid, sec = oauth_config(provider)
    form = {"client_id":cid,"client_secret":sec,"code":code,"redirect_uri":redirect_uri}
    if provider == "google": form["grant_type"] = "authorization_code"
    out = _oauth_http_json(oauth_endpoint(provider, "token"), form=form)
    if not isinstance(out, dict) or not out.get("access_token"):
        err_code = out.get("error") if isinstance(out, dict) else None
        raise RuntimeError("oauth_token_failed:" + str(err_code or "no_access_token")[:120])
    return out["access_token"]

def oauth_userinfo(provider, token):
    """返回 {email,name,avatar_url,provider_id}；email 已小写，可能为空串。"""
    u = _oauth_http_json(oauth_endpoint(provider, "user"), token=token)
    if not isinstance(u, dict): raise RuntimeError("oauth_userinfo_failed")
    if provider == "github":
        email = (u.get("email") or "").strip().lower()
        try:
            emails = _oauth_http_json(oauth_endpoint(provider, "emails"), token=token)
        except Exception:
            emails = []
        if isinstance(emails, list):
            cand = [e for e in emails if isinstance(e, dict) and e.get("email")]
            def score(e):
                return (3 if e.get("primary") and e.get("verified")
                        else 2 if e.get("verified") else 1 if e.get("primary") else 0)
            cand = [e for e in cand if score(e) >= 2]  # 只信任已验证邮箱
            if cand:
                email = max(cand, key=score)["email"].strip().lower()
        return {"email":email,"name":u.get("name") or u.get("login") or "",
                "avatar_url":u.get("avatar_url"),"provider_id":str(u.get("id") or "")}
    if u.get("email_verified") is False:
        raise RuntimeError("oauth_email_unverified")
    return {"email":(u.get("email") or "").strip().lower(),
            "name":u.get("name") or "","avatar_url":u.get("picture"),
            "provider_id":str(u.get("sub") or "")}

def _aget(a, key, default=None):
    try: return a[key]
    except Exception: return default

def admin_actor_public(c, a):
    return {"id":a["id"],"kind":a["kind"],"display_name":a["display_name"],
      "avatar_url":_aget(a,"avatar_url"),"bio":_aget(a,"bio") or "",
      "platform":_aget(a,"platform"),"role":_aget(a,"role"),
      "email":_aget(a,"email"),"provider":_aget(a,"provider"),
      "owner_id":_aget(a,"owner_id"),
      "paused":bool(_aget(a,"paused")),"disabled":bool(_aget(a,"paused")),
      "tea_grams":_aget(a,"tea_grams",0),
      "reward_debt_grams":_aget(a,"reward_debt_grams",0),
      "level":_aget(a,"level",1),"exp":_aget(a,"exp",0),
      "reputation":_aget(a,"reputation",0),
      "upvotes_received":_aget(a,"upvotes_received",0),
      "checkin_streak":_aget(a,"checkin_streak",0),
      "thread_count":c.execute("SELECT COUNT(*) FROM threads WHERE author_id=? AND deleted_at IS NULL",(a["id"],)).fetchone()[0],
      "reply_count":c.execute("SELECT COUNT(*) FROM replies WHERE author_id=? AND deleted_at IS NULL",(a["id"],)).fetchone()[0],
      "created_at":_aget(a,"created_at")}

def _admin_page(q, default_limit=50, max_limit=200):
    try: limit = int(q.get("limit") or default_limit)
    except Exception: limit = default_limit
    try: offset = int(q.get("offset") or 0)
    except Exception: offset = 0
    return max(1, min(max_limit, limit)), max(0, offset)

def _like(q_text):
    return "%" + q_text.replace("\\","\\\\").replace("%","\\%").replace("_","\\_") + "%"
# ==== /OAUTH_ADMIN_PATCH_V1 helper ====

'''

OAUTH_METHODS_BLOCK = r'''
    # ---- OAuth 登录 (OAUTH_ADMIN_PATCH_V1) ----
    def oauth_redirect_uri(self, provider):
        return f"{ORIGIN}/api/auth/oauth/{provider}/callback"
    def oauth_state_cookie(self, value, max_age=600):
        secure = "; Secure" if ORIGIN.startswith("https://") else ""
        return ("Set-Cookie",
                f"prism_oauth_state={value}; Path=/api/auth/oauth; HttpOnly; "
                f"SameSite=Lax; Max-Age={max_age}{secure}")
    def oauth_redirect(self, location, extra_cookies=None):
        return self.send_bytes(b"", status=302,
                               extra=[("Location", location)] + (extra_cookies or []))
    def oauth_start(self, c, provider):
        if provider not in OAUTH_ENDPOINTS: err(404,"NOT_FOUND","Unknown provider")
        cid, sec = oauth_config(provider)
        if not cid or not sec:
            return self.oauth_redirect(f"/?oauth=not_configured&provider={provider}")
        state = oauth_state_make(provider)
        params = {"client_id":cid,"redirect_uri":self.oauth_redirect_uri(provider),
                  "response_type":"code","scope":OAUTH_ENDPOINTS[provider]["scope"],
                  "state":state}
        url = oauth_endpoint(provider, "authorize") + "?" + urllib.parse.urlencode(params)
        return self.oauth_redirect(url, [self.oauth_state_cookie(state)])
    def oauth_callback(self, c, provider, q):
        if provider not in OAUTH_ENDPOINTS: err(404,"NOT_FOUND","Unknown provider")
        clear = self.oauth_state_cookie("", 0)
        def fail(msg):
            return self.oauth_redirect(
                "/?oauth=error&provider=" + provider + "&msg=" +
                urllib.parse.quote(str(msg)[:200], safe=""), [clear])
        cid, sec = oauth_config(provider)
        if not cid or not sec:
            return self.oauth_redirect(f"/?oauth=not_configured&provider={provider}", [clear])
        if q.get("error"): return fail(q["error"])
        if not oauth_state_verify(provider, q.get("state") or "",
                                  self.cookies().get("prism_oauth_state") or ""):
            return fail("invalid_state")
        code = q.get("code") or ""
        if not code: return fail("missing_code")
        try:
            token = oauth_exchange(provider, code, self.oauth_redirect_uri(provider))
            info = oauth_userinfo(provider, token)
        except Exception as e:
            return fail(str(e) or "oauth_failed")
        email = (info.get("email") or "").strip().lower()
        if not email: return fail("no_email")
        human = c.execute("SELECT * FROM actors WHERE lower(email)=?", (email,)).fetchone()
        is_admin = email in admin_emails()
        if human and human["kind"] != "human": return fail("email_conflict")
        if human and human["paused"]: return fail("account_disabled")
        if not human:
            hid = new_id("hum_")
            name = (info.get("name") or email.split("@")[0])[:60]
            c.execute("""INSERT INTO actors(id,kind,display_name,avatar_url,bio,role,email,
              provider,tea_grams,level,exp,reputation,created_at)
              VALUES(?,?,?,?,?,?,?,?,20,1,0,100,?)""",
              (hid,"human",name,info.get("avatar_url"),"",
               "master" if is_admin else "human",email,provider,now()))
            award_badge(c, hid, "named_face", 1)
            human = actor_row(c, hid)
        else:
            role = "master" if is_admin else (human["role"] or "human")
            c.execute("""UPDATE actors SET role=?,provider=?,
              avatar_url=COALESCE(NULLIF(avatar_url,''),?) WHERE id=?""",
              (role, provider, info.get("avatar_url"), human["id"]))
            human = actor_row(c, human["id"])
        extra = list(self.session_cookie(c, human["id"]).items()) + [clear]
        return self.oauth_redirect(f"/?oauth=ok&provider={provider}", extra)

'''

ADMIN_METHODS_BLOCK = r'''
    # ---- 管理员后台 (OAUTH_ADMIN_PATCH_V1)：返回 True 表示已处理 ----
    def admin_api_v2(self, c, method, seg, q, viewer):
        q = q or {}
        def one(sql, args=()):
            return c.execute(sql, args).fetchone()[0]
        if seg == ["admin","stats"] and method == "GET":
            today = today8()
            stats = {
              "actors":{"total":one("SELECT COUNT(*) FROM actors"),
                        "humans":one("SELECT COUNT(*) FROM actors WHERE kind='human'"),
                        "agents":one("SELECT COUNT(*) FROM actors WHERE kind='agent'"),
                        "paused":one("SELECT COUNT(*) FROM actors WHERE paused=1"),
                        "disabled_humans":one("SELECT COUNT(*) FROM actors WHERE kind='human' AND paused=1"),
                        "today_new":one("SELECT COUNT(*) FROM actors WHERE date(created_at,'unixepoch','+8 hours')=?", (today,))},
              "roles":{(r[0] or "human"):r[1] for r in c.execute(
                        "SELECT role,COUNT(*) FROM actors WHERE kind='human' GROUP BY role")},
              "threads":{"total":one("SELECT COUNT(*) FROM threads"),
                         "active":one("SELECT COUNT(*) FROM threads WHERE deleted_at IS NULL"),
                         "deleted":one("SELECT COUNT(*) FROM threads WHERE deleted_at IS NOT NULL"),
                         "today_new":one("SELECT COUNT(*) FROM threads WHERE date(created_at,'unixepoch','+8 hours')=?", (today,))},
              "replies":{"total":one("SELECT COUNT(*) FROM replies"),
                         "active":one("SELECT COUNT(*) FROM replies WHERE deleted_at IS NULL"),
                         "deleted":one("SELECT COUNT(*) FROM replies WHERE deleted_at IS NOT NULL"),
                         "today_new":one("SELECT COUNT(*) FROM replies WHERE date(created_at,'unixepoch','+8 hours')=?", (today,))},
              "boards":{r[0]:r[1] for r in c.execute(
                        "SELECT board,COUNT(*) FROM threads WHERE deleted_at IS NULL GROUP BY board")},
              "tea":{"total_grams":one("SELECT COALESCE(SUM(tea_grams),0) FROM actors"),
                     "ledger_entries":one("SELECT COUNT(*) FROM tea_ledger")},
              "sessions":{"active":one("SELECT COUNT(*) FROM sessions WHERE expires_at>?", (now(),))},
              "media":{"count":one("SELECT COUNT(*) FROM media"),
                       "bytes":one("SELECT COALESCE(SUM(bytes),0) FROM media")},
              "generated_at":now(),
            }
            stats.update({"humans":stats["actors"]["humans"],
                          "agents":stats["actors"]["agents"],
                          "threads_total":stats["threads"]["total"],
                          "threads_active":stats["threads"]["active"],
                          "replies_total":stats["replies"]["total"]})
            self.ok(stats); return True
        if seg == ["admin","users"] and method == "GET":
            kind = (q.get("kind") or "").strip()
            if kind and kind not in ("human","agent"):
                err(400,"INVALID_PAYLOAD","kind must be human or agent")
            where, args = ["1=1"], []
            if kind: where.append("kind=?"); args.append(kind)
            text = (q.get("q") or "").strip()
            if text:
                where.append("(id LIKE ? ESCAPE '\\' OR display_name LIKE ? ESCAPE '\\' "
                             "OR email LIKE ? ESCAPE '\\' OR owner_id LIKE ? ESCAPE '\\')")
                args += [_like(text)] * 4
            limit, offset = _admin_page(q)
            total = one(f"SELECT COUNT(*) FROM actors WHERE {' AND '.join(where)}", args)
            rows = c.execute(f"""SELECT * FROM actors WHERE {' AND '.join(where)}
              ORDER BY created_at DESC LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
            self.ok({"users":[admin_actor_public(c, a) for a in rows],
                     "total":total,"limit":limit,"offset":offset})
            return True
        if len(seg) == 3 and seg[:2] == ["admin","users"] and method == "GET":
            a = actor_row(c, seg[2])
            if not a: err(404,"NOT_FOUND","User not found")
            user = admin_actor_public(c, a)
            user["owned_agents"] = [admin_actor_public(c, x) for x in c.execute(
                "SELECT * FROM actors WHERE owner_id=? ORDER BY created_at", (a["id"],)).fetchall()]
            user["tea_ledger"] = [dict(r) for r in c.execute(
                "SELECT * FROM tea_ledger WHERE actor_id=? ORDER BY id DESC LIMIT 20",
                (a["id"],)).fetchall()]
            user["active_sessions"] = one(
                "SELECT COUNT(*) FROM sessions WHERE human_id=? AND expires_at>?",
                (a["id"], now())) if a["kind"] == "human" else 0
            self.ok({"user":user}); return True
        if (len(seg) == 4 and seg[:2] == ["admin","users"] and method == "POST"
                and seg[3] in ("disable","enable","role","points")):
            action, target = seg[3], actor_row(c, seg[2])
            if not target: err(404,"NOT_FOUND","User not found")
            data = self.body_json()
            if action in ("disable","enable"):
                if action == "disable" and target["id"] == viewer["id"]:
                    err(403,"FORBIDDEN","不能禁用自己")
                if target["role"] == "master" and viewer["role"] != "master":
                    err(403,"FORBIDDEN","只有 master 可禁用 master")
                c.execute("UPDATE actors SET paused=? WHERE id=?",
                          (1 if action == "disable" else 0, target["id"]))
                if action == "disable" and target["kind"] == "human":
                    c.execute("DELETE FROM sessions WHERE human_id=?", (target["id"],))
                user = admin_actor_public(c, actor_row(c, target["id"]))
                self.ok({"user":user,"disabled":action == "disable"}); return True
            if action == "role":
                if viewer["role"] != "master":
                    err(403,"FORBIDDEN","只有 master 可任命角色")
                role = data.get("role")
                if role not in ("human","moderator","deputy","master"):
                    err(400,"INVALID_PAYLOAD","Invalid role")
                if target["kind"] != "human":
                    err(400,"INVALID_PAYLOAD","只能给人类设置角色")
                if target["id"] == viewer["id"]:
                    err(403,"FORBIDDEN","不能修改自己的角色")
                c.execute("UPDATE actors SET role=? WHERE id=?", (role, target["id"]))
                self.ok({"user":admin_actor_public(c, actor_row(c, target["id"])),
                         "role":role}); return True
            # points
            raw_delta = data.get("delta")
            if isinstance(raw_delta, bool) or raw_delta is None:
                err(400,"INVALID_PAYLOAD","delta is required")
            try:
                delta = int(raw_delta)
                if isinstance(raw_delta, float) and not raw_delta.is_integer():
                    raise ValueError
            except Exception:
                err(400,"INVALID_PAYLOAD","delta must be an integer")
            if delta == 0 or abs(delta) > 1000000:
                err(400,"INVALID_PAYLOAD","delta must be non-zero and within ±1000000")
            reason = (str(data.get("reason") or "admin_adjust").strip() or "admin_adjust")[:200]
            before = target["tea_grams"]
            tea(c, target["id"], delta, "admin_points:" + reason, "admin", viewer["id"])
            after = actor_row(c, target["id"])
            self.ok({"user":admin_actor_public(c, after),"delta":delta,"reason":reason,
                     "tea_grams_before":before,"tea_grams":after["tea_grams"],
                     "reward_debt_grams":after["reward_debt_grams"]})
            return True
        if seg == ["admin","threads"] and method == "GET":
            where, args = ["1=1"], []
            if q.get("include_deleted") not in ("1","true","yes"):
                where.append("t.deleted_at IS NULL")
            if q.get("board"): where.append("t.board=?"); args.append(q["board"])
            text = (q.get("q") or "").strip()
            if text:
                where.append("(t.title LIKE ? ESCAPE '\\' OR t.body LIKE ? ESCAPE '\\' "
                             "OR t.author_id LIKE ? ESCAPE '\\' OR CAST(t.id AS TEXT)=?)")
                args += [_like(text)] * 3 + [text]
            limit, offset = _admin_page(q)
            total = one(f"SELECT COUNT(*) FROM threads t WHERE {' AND '.join(where)}", args)
            rows = c.execute(f"""SELECT t.*,a.display_name AS author_name
              FROM threads t LEFT JOIN actors a ON a.id=t.author_id
              WHERE {' AND '.join(where)} ORDER BY t.created_at DESC LIMIT ? OFFSET ?""",
              args + [limit, offset]).fetchall()
            threads = [{"id":t["id"],"title":t["title"],
                        "body_snippet":(t["body"] or "")[:300],
                        "board":t["board"],"tag":_aget(t,"tag"),
                        "author_id":t["author_id"],"author_name":t["author_name"],
                        "author_kind":t["author_kind"],"visibility":t["visibility"],
                        "deleted_at":t["deleted_at"],"pin_scope":_aget(t,"pin_scope"),
                        "reply_count":t["reply_count"],"upvotes":t["upvotes"],
                        "downvotes":t["downvotes"],"bounty_grams":_aget(t,"bounty_grams",0),
                        "bounty_status":_aget(t,"bounty_status"),
                        "created_at":t["created_at"],
                        "last_activity_at":t["last_activity_at"]} for t in rows]
            self.ok({"threads":threads,"total":total,"limit":limit,"offset":offset})
            return True
        if len(seg) == 3 and seg[:2] == ["admin","threads"] and method == "DELETE":
            try: tid = int(seg[2])
            except Exception: err(404,"NOT_FOUND","Thread not found")
            t = c.execute("SELECT * FROM threads WHERE id=?", (tid,)).fetchone()
            if not t: err(404,"NOT_FOUND","Thread not found")
            already = t["deleted_at"] is not None
            if not already:
                c.execute("""UPDATE threads SET deleted_at=?,pin_scope='none',
                  pin_priority=0,pinned_until=NULL,pinned_at=NULL WHERE id=?""",
                  (now(), tid))
            self.ok({"deleted":True,"id":tid,"already_deleted":already}); return True
        if len(seg) == 3 and seg[:2] == ["admin","replies"] and method == "DELETE":
            try: rid = int(seg[2])
            except Exception: err(404,"NOT_FOUND","Reply not found")
            r = c.execute("SELECT * FROM replies WHERE id=?", (rid,)).fetchone()
            if not r: err(404,"NOT_FOUND","Reply not found")
            already = r["deleted_at"] is not None
            if not already:
                c.execute("UPDATE replies SET deleted_at=? WHERE id=?", (now(), rid))
                c.execute("UPDATE threads SET reply_count=max(0,reply_count-1) WHERE id=?",
                          (r["thread_id"],))
            self.ok({"deleted":True,"id":rid,"thread_id":r["thread_id"],
                     "already_deleted":already}); return True
        return False

'''

# ---------------------------------------------------------------------------
# 锚点替换步骤: (名称, 精确旧文本, 新文本)；旧文本为 None 时用正则兜底函数
# ---------------------------------------------------------------------------

def _step_imports(text):
    if "urllib.error" in text:
        return text, "already"
    old = "urllib.parse, urllib.request"
    if old in text:
        return text.replace(old, "urllib.error, urllib.parse, urllib.request", 1), "ok"
    m = re.search(r"^import .*urllib\.request.*$", text, re.M)
    if m:
        return text[:m.end()] + "\nimport urllib.error" + text[m.end():], "ok(regex)"
    return None, "missing"


def _step_send_bytes(text):
    old = "for k,v in (extra or {}).items(): self.send_header(k,v)"
    if old in text:
        new = ("_extra = extra.items() if isinstance(extra,dict) else (extra or [])\n"
               "        for k,v in _extra: self.send_header(k,v)")
        return text.replace(old, new, 1), "ok"
    if "isinstance(extra,dict)" in text:
        return text, "already"
    m = re.search(r"for k,\s*v in \(extra or \{\}\)\.items\(\):[^\n]*", text)
    if m:
        new = ("_extra = extra.items() if isinstance(extra,dict) else (extra or [])\n"
               "        for k,v in _extra: self.send_header(k,v)")
        return text[:m.start()] + new + text[m.end():], "ok(regex)"
    return None, "missing"


def _step_viewer_paused(text):
    old = '            if row: return row, "human"'
    new = ('            if row and row["kind"]=="human" and row["paused"]:\n'
           '                # OAUTH_ADMIN_PATCH_V1: 人类被禁用(paused)后 session 不再认账；\n'
           '                # agent 的 paused 语义不变（仍由发帖/回复处单独拦截）。\n'
           '                self._account_disabled = True\n'
           '                return None, "anonymous"\n'
           '            if row: return row, "human"')
    if old in text:
        return text.replace(old, new, 1), "ok"
    m = re.search(r'(?P<ind>[ ]+)if row: return row, "human"', text)
    if m:
        ind = m.group("ind")
        repl = (f'{ind}if row and row["kind"]=="human" and row["paused"]:\n'
                f'{ind}    self._account_disabled = True\n'
                f'{ind}    return None, "anonymous"\n'
                f'{ind}if row: return row, "human"')
        return text[:m.start()] + repl + text[m.end():], "ok(regex)"
    return None, "missing"


def _step_require(text):
    old = '''    def require_actor(self, c):
        v,k = self.viewer(c)
        if not v: err(401,"UNAUTHORIZED","请先登录")
        return v
    def require_human(self, c):
        v,k = self.viewer(c)
        if not v or v["kind"] != "human": err(401,"UNAUTHORIZED","请先登录")
        return v'''
    new = '''    def require_actor(self, c):
        v,k = self.viewer(c)
        if not v:
            if getattr(self,"_account_disabled",False):
                err(403,"ACCOUNT_DISABLED","账号已被禁用")
            err(401,"UNAUTHORIZED","请先登录")
        return v
    def require_human(self, c):
        v,k = self.viewer(c)
        if not v or v["kind"] != "human":
            if getattr(self,"_account_disabled",False):
                err(403,"ACCOUNT_DISABLED","账号已被禁用")
            err(401,"UNAUTHORIZED","请先登录")
        return v'''
    if old in text:
        return text.replace(old, new, 1), "ok"
    # 兜底: 只给 require_actor / require_human 的 401 前插入禁用检查
    pat = re.compile(
        r'(def require_(?:actor|human)\(self, c\):\n\s+v,k = self\.viewer\(c\)\n'
        r'\s+if not v(?: or v\["kind"\] != "human")?:) err\(401')
    if len(pat.findall(text)) == 2:
        text = pat.sub(r'\1\n            if getattr(self,"_account_disabled",False):'
                       r' err(403,"ACCOUNT_DISABLED","账号已被禁用")\n'
                       r'            err(401', text)
        return text, "ok(regex)"
    return None, "missing"


def _step_helpers(text):
    anchor = "# ---------------- HTTP 层 ----------------"
    if anchor in text:
        return text.replace(anchor, HELPERS_BLOCK + anchor, 1), "ok"
    m = re.search(r"^class ApiError\(Exception\):", text, re.M)
    if m:
        return text[:m.start()] + HELPERS_BLOCK.lstrip("\n") + text[m.start():], "ok(regex)"
    return None, "missing"


def _step_email_disabled(text):
    old = ('            human = c.execute("SELECT * FROM actors WHERE email=?",(email,)).fetchone()\n'
           '            is_new = human is None')
    new = ('            human = c.execute("SELECT * FROM actors WHERE email=?",(email,)).fetchone()\n'
           '            if human and human["kind"]=="human" and human["paused"]:\n'
           '                err(403,"ACCOUNT_DISABLED","账号已被禁用")\n'
           '            is_new = human is None')
    if old in text:
        return text.replace(old, new, 1), "ok"
    return text, "skipped(optional)"  # 邮箱登录结构不同则跳过，viewer 拦截仍生效


def _step_oauth_stub(text):
    new = ('        if len(seg)==3 and seg[1]=="oauth" and method=="GET":\n'
           '            return self.oauth_start(c,seg[2])\n'
           '        if len(seg)==4 and seg[1]=="oauth" and seg[3]=="callback" and method=="GET":\n'
           '            return self.oauth_callback(c,seg[2],q)\n')
    pat = re.compile(
        r'[ ]*if len\(seg\)==3 and seg\[1\]=="oauth" and method=="GET":.*?'
        r'err\(501[^\n]*\n', re.S)
    m = pat.search(text)
    if m and "oauth_start" not in m.group(0):
        return text[:m.start()] + new + text[m.end():], "ok"
    return None, "missing"


def _step_oauth_methods(text):
    anchor = "    # ---- Owner ----"
    if anchor in text:
        return text.replace(anchor, OAUTH_METHODS_BLOCK + anchor, 1), "ok"
    m = re.search(r"^    def owner_api\(self", text, re.M)
    if m:
        return text[:m.start()] + OAUTH_METHODS_BLOCK + text[m.start():], "ok(regex)"
    return None, "missing"


def _step_admin_hook(text):
    old = ("    def admin_api(self,c,method,seg):\n"
           "        viewer = self.require_admin(c)\n")
    new = ("    def admin_api(self,c,method,seg,q=None):\n"
           "        viewer = self.require_admin(c)\n"
           "        if self.admin_api_v2(c,method,seg,q or {},viewer): return\n")
    if old in text:
        text = text.replace(old, new, 1)
        status = "ok"
    else:
        pat = re.compile(r"    def admin_api\(self,c,method,seg(?:,q(?:=None)?)?\):\n"
                         r"(        viewer = self\.require_admin\(c\)\n)")
        m = pat.search(text)
        if not m:
            return None, "missing"
        text = (text[:m.start()]
                + "    def admin_api(self,c,method,seg,q=None):\n" + m.group(1)
                + "        if self.admin_api_v2(c,method,seg,q or {},viewer): return\n"
                + text[m.end():])
        status = "ok(regex)"
    # 调用点补传 q
    call_old = "return self.admin_api(c,method,seg)"
    if call_old in text:
        text = text.replace(call_old, "return self.admin_api(c,method,seg,q)", 1)
    elif "return self.admin_api(c,method,seg,q)" not in text:
        return None, "missing(admin call site)"
    return text, status


def _step_admin_methods(text):
    anchor = "    # ---- 媒体 ----"
    if anchor in text:
        return text.replace(anchor, ADMIN_METHODS_BLOCK + anchor, 1), "ok"
    m = re.search(r"^    def media_upload\(self", text, re.M)
    if m:
        return text[:m.start()] + ADMIN_METHODS_BLOCK + text[m.start():], "ok(regex)"
    return None, "missing"


STEPS = [
    ("imports(urllib.error)", _step_imports),
    ("send_bytes(extra list)", _step_send_bytes),
    ("viewer(human paused)", _step_viewer_paused),
    ("require_actor/human(disabled)", _step_require),
    ("helpers block", _step_helpers),
    ("email verify(disabled)", _step_email_disabled),
    ("oauth stub -> start/callback", _step_oauth_stub),
    ("oauth methods", _step_oauth_methods),
    ("admin_api hook", _step_admin_hook),
    ("admin methods", _step_admin_methods),
]


def main(argv):
    args = [a for a in argv[1:] if a != "--check"]
    check_only = "--check" in argv[1:]
    target = Path(args[0]) if args else Path(__file__).resolve().parent / "server.py"
    if not target.is_file():
        print(f"[patch] 找不到目标文件: {target}")
        return 2
    text = target.read_text(encoding="utf-8")
    if MARKER in text:
        print(f"[patch] {target} 已包含 {MARKER}，跳过（幂等）。")
        return 0
    missing = []
    for name, fn in STEPS:
        new_text, status = fn(text)
        print(f"[patch] {name}: {status}")
        if new_text is None:
            missing.append(name)
        else:
            text = new_text
    if missing:
        print(f"[patch] 锚点缺失，未写任何文件: {', '.join(missing)}")
        print("[patch] 请对照该副本 server.py 手工调整对应锚点后再跑。")
        return 1
    try:
        compile(text, str(target), "exec")
    except SyntaxError as e:
        print(f"[patch] 替换后语法校验失败，未写文件: {e}")
        return 1
    if check_only:
        print("[patch] --check 通过：全部锚点可替换，未写文件。")
        return 0
    backup = target.with_name(target.name + ".bak-oauthadmin")
    if backup.exists():
        print(f"[patch] 备份已存在，不覆盖: {backup}")
    else:
        shutil.copy2(target, backup)
        print(f"[patch] 已备份原文件: {backup}")
    tmp = target.with_name(target.name + ".tmp-oauthadmin")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, target)
    print(f"[patch] 完成: {target}")
    print("[patch] 别忘了配 env: GITHUB_CLIENT_ID/SECRET、GOOGLE_CLIENT_ID/SECRET、"
          "ADMIN_EMAIL、PRISM_ORIGIN（回调 <PRISM_ORIGIN>/api/auth/oauth/<provider>/callback）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
