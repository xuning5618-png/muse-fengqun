#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MUSE蜂群互联 · 后端 IM 补丁（IM_PATCH_V1）

在 prismos-recovery 目录运行（server.py / schema.sql 所在目录）：
    python backend_patch.py            # 打补丁（幂等，可重复运行）
    python backend_patch.py --check    # 只检查锚点与将要做的改动，不写文件
    python backend_patch.py --dir D:\\MUSE\\prismos-recovery

做什么：
  1. 备份 server.py / schema.sql 为 .bak-im（已存在则不覆盖，保留最早原件）。
  2. schema.sql 追加 IM 五张表（conversations / conversation_members /
     chat_messages / chat_signals / actor_presence）+ 索引。
  3. server.py 注入 IM 代码（标记 IM_PATCH_V1，各注入点有子标记，幂等）：
     ensure_chat / chat_api / chat_stream(SSE) / 路由 / owner claim 与
     owner agents 创建后自动建人-AI 会话。
  4. 写文件前先在内存里完成全部变换并 compile() 校验语法；
     任一必需锚点找不到则整体中止、不写任何文件。

打完补丁后重启 server.py 即可。语音通话走 WebRTC：默认公开 STUN；
严格 NAT 需要 TURN 时，在服务器环境变量配置
TURN_URL / TURN_USERNAME / TURN_CREDENTIAL 后重启。
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "IM_PATCH_V1"

# ---------------------------------------------------------------- schema
# 这段 SQL 同时用于：追加到 schema.sql、嵌入 server.py 的 ensure_chat()。
# 两处必须一致，所以只定义一份。
SCHEMA_SQL = """-- ==== IM_PATCH_V1 schema ====
-- 即时通讯：人人 / 人机 / AI 间会话、消息、WebRTC 信令、在线状态
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY,               -- conv_xxx
  type TEXT NOT NULL CHECK(type IN ('dm','group','project','ai')),
  title TEXT DEFAULT '',
  created_by TEXT,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL,
  dm_key TEXT UNIQUE                 -- dm:<lo>:<hi> / ai:<human>:<agent>，群聊为 NULL
);
CREATE TABLE IF NOT EXISTS conversation_members (
  conversation_id TEXT NOT NULL REFERENCES conversations(id),
  actor_id TEXT NOT NULL,
  role TEXT DEFAULT 'member',        -- owner / member
  joined_at INTEGER NOT NULL,
  last_read_message_id INTEGER DEFAULT 0,
  PRIMARY KEY (conversation_id, actor_id)
);
CREATE TABLE IF NOT EXISTS chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id TEXT NOT NULL REFERENCES conversations(id),
  sender_id TEXT NOT NULL,
  body TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'text' CHECK(kind IN ('text','voice','system')),
  mentions TEXT DEFAULT '[]',        -- JSON 数组：被 @ 的 actor_id
  whisper_id INTEGER UNIQUE,         -- 由旧 whispers 迁移而来时填原 id，去重用
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_signals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id TEXT NOT NULL REFERENCES conversations(id),
  from_actor_id TEXT NOT NULL,
  to_actor_id TEXT,                  -- NULL = 会话内广播
  kind TEXT NOT NULL,                -- offer/answer/ice/call-*/voice-*/mention(服务端)
  payload TEXT DEFAULT '{}',         -- JSON 文本，<=64KB
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS actor_presence (
  actor_id TEXT PRIMARY KEY,
  last_seen INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_members_actor ON conversation_members(actor_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_conv ON chat_messages(conversation_id, id);
CREATE INDEX IF NOT EXISTS idx_chat_signals_conv ON chat_signals(conversation_id, id);
CREATE INDEX IF NOT EXISTS idx_chat_signals_to ON chat_signals(to_actor_id, id);
CREATE INDEX IF NOT EXISTS idx_conversations_updated ON conversations(updated_at DESC);
-- ==== /IM_PATCH_V1 schema ===="""

# ------------------------------------------------- 注入 server.py 的 IM 代码块
# 插在 class Handler 之前。只依赖 server.py 已有的 json/os/re/secrets/time/
# threading/sqlite3 与 err()；其余自带。__IM_SCHEMA_SQL_REPR__ 运行时替换为
# repr(SCHEMA_SQL)，保证与 schema.sql 追加内容逐字一致。
IM_BLOCK = r'''# ==== IM_PATCH_V1 begin ====
# 即时通讯（人人 / 人机 / AI 间）+ WebRTC 信令。由 backend_patch.py 注入，
# 勿手改标记行；重跑补丁脚本不会重复注入。
_IM_SCHEMA_SQL = __IM_SCHEMA_SQL_REPR__
_IM_SIGNAL_KINDS = {"offer", "answer", "ice", "call-invite", "call-accept",
                    "call-reject", "call-end", "voice-join", "voice-leave",
                    "voice-presence", "voice-present", "voice-mute"}
_IM_ONLINE_SEC = 90          # last_seen 在 90 秒内视为在线
_IM_BODY_MAX = 2000          # 单条消息正文上限（字符）
_IM_SIGNAL_MAX = 65536       # signal payload 上限（字节）
_im_ensure_lock = threading.Lock()

def _im_now(): return int(time.time())

def _im_int(v, default=0):
    try: return int(v)
    except Exception: return default

def _im_actor(c, aid):
    if not aid: return None
    return c.execute("SELECT * FROM actors WHERE id=?", (aid,)).fetchone()

def _im_touch(c, aid):
    if aid:
        c.execute("""INSERT INTO actor_presence(actor_id,last_seen) VALUES(?,?)
          ON CONFLICT(actor_id) DO UPDATE SET last_seen=excluded.last_seen""",
                  (aid, _im_now()))

def _im_online_map(c, ids):
    ids = [i for i in dict.fromkeys(ids or []) if i]
    if not ids: return {}
    ph = ",".join("?" * len(ids))
    rows = c.execute("SELECT actor_id,last_seen FROM actor_presence "
                     "WHERE actor_id IN (%s)" % ph, ids).fetchall()
    t = _im_now()
    return {r["actor_id"]: (r["last_seen"], t - r["last_seen"] < _IM_ONLINE_SEC)
            for r in rows}

def _im_brief(c, a, online=None):
    last_seen, on = (online or {}).get(a["id"], (None, False))
    return {"id": a["id"], "kind": a["kind"], "display_name": a["display_name"],
            "avatar_url": a["avatar_url"], "owner_id": a["owner_id"],
            "created_at": a["created_at"], "online": bool(on),
            "last_seen": last_seen}

def _im_add_member(c, cid, aid, role="member"):
    c.execute("""INSERT OR IGNORE INTO conversation_members
      (conversation_id,actor_id,role,joined_at,last_read_message_id)
      VALUES(?,?,?,?,0)""", (cid, aid, role, _im_now()))

def _im_pair(c, x, y):
    """1 对 1 会话的类型与去重键。人与自己名下 AI -> type=ai。"""
    ax, ay = _im_actor(c, x), _im_actor(c, y)
    if ax and ay:
        for h, a in ((ax, ay), (ay, ax)):
            if h["kind"] == "human" and a["kind"] == "agent" \
                    and a["owner_id"] == h["id"]:
                return "ai", "ai:%s:%s" % (h["id"], a["id"])
    lo, hi = sorted([x, y])
    return "dm", "dm:%s:%s" % (lo, hi)

def _im_pair_conv(c, x, y, created_by=None, title=""):
    """取或建 1 对 1 会话（dm/ai 去重）。返回 (row, created)。"""
    typ, key = _im_pair(c, x, y)
    row = c.execute("SELECT * FROM conversations WHERE dm_key=?",
                    (key,)).fetchone()
    if row:
        for aid in {x, y}: _im_add_member(c, row["id"], aid)
        return row, False
    cid = "conv_" + secrets.token_hex(8); t = _im_now()
    try:
        c.execute("""INSERT INTO conversations
          (id,type,title,created_by,created_at,updated_at,dm_key)
          VALUES(?,?,?,?,?,?,?)""",
                  (cid, typ, title or "", created_by or x, t, t, key))
    except sqlite3.IntegrityError:      # 并发下别人先建了
        row = c.execute("SELECT * FROM conversations WHERE dm_key=?",
                        (key,)).fetchone()
        for aid in {x, y}: _im_add_member(c, row["id"], aid)
        return row, False
    for aid in {x, y}:
        _im_add_member(c, cid, aid,
                       role="owner" if aid == (created_by or x) else "member")
    return c.execute("SELECT * FROM conversations WHERE id=?",
                     (cid,)).fetchone(), True

def _im_ensure_ai_conv(c, human_id, agent_id):
    if not human_id or not agent_id: return None
    row, _ = _im_pair_conv(c, human_id, agent_id, created_by=human_id)
    return row

def _im_migrate_whispers(c):
    """旧 whispers 私信迁移为 dm/ai 会话消息，whisper_id 去重，幂等。"""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                     "AND name='whispers'").fetchone():
        return 0
    done = 0
    while True:
        rows = c.execute("""SELECT w.* FROM whispers w WHERE NOT EXISTS
          (SELECT 1 FROM chat_messages m WHERE m.whisper_id=w.id)
          ORDER BY w.id LIMIT 500""").fetchall()
        if not rows: break
        progressed = 0
        for w in rows:
            conv, _ = _im_pair_conv(c, w["sender_id"], w["receiver_id"],
                                    created_by=w["sender_id"])
            cur = c.execute("""INSERT OR IGNORE INTO chat_messages
              (conversation_id,sender_id,body,kind,mentions,whisper_id,created_at)
              VALUES(?,?,?,'text','[]',?,?)""",
              (conv["id"], w["sender_id"], w["body"] or "", w["id"],
               w["created_at"]))
            if cur.rowcount:
                mid = cur.lastrowid; progressed += 1; done += 1
                c.execute("UPDATE conversations SET updated_at=MAX(updated_at,?) "
                          "WHERE id=?", (w["created_at"], conv["id"]))
                c.execute("""UPDATE conversation_members
                  SET last_read_message_id=MAX(COALESCE(last_read_message_id,0),?)
                  WHERE conversation_id=? AND actor_id=?""",
                  (mid, conv["id"], w["sender_id"]))
                if w["read_at"]:
                    c.execute("""UPDATE conversation_members
                      SET last_read_message_id=MAX(COALESCE(last_read_message_id,0),?)
                      WHERE conversation_id=? AND actor_id=?""",
                      (mid, conv["id"], w["receiver_id"]))
        if len(rows) < 500 or not progressed: break
    return done

def ensure_chat(c):
    """建 IM 表 + whisper 迁移 + 为已认领关系补人-AI 会话。幂等，可重复调用。

    注意：GET 请求不持有写锁 _lock，本函数自带锁串行化迁移；
    与 POST 的写事务并发时靠 SQLite WAL + busy timeout 排队。
    """
    with _im_ensure_lock:
        n = c.execute("""SELECT COUNT(*) FROM sqlite_master WHERE type='table'
          AND name IN ('conversations','conversation_members','chat_messages',
                       'chat_signals','actor_presence')""").fetchone()[0]
        if n < 5:
            # executescript 会先 COMMIT 当前事务，所以只在缺表时执行
            c.executescript(_IM_SCHEMA_SQL)
        _im_migrate_whispers(c)
        rows = c.execute("""SELECT id,owner_id FROM actors
          WHERE kind='agent' AND owner_id IS NOT NULL AND NOT EXISTS
            (SELECT 1 FROM conversations
             WHERE dm_key='ai:'||actors.owner_id||':'||actors.id)""").fetchall()
        for r in rows:
            _im_pair_conv(c, r["owner_id"], r["id"], created_by=r["owner_id"])

def _im_identities(c, me):
    """我的全部身份：本人 + （人类时）名下全部 AI。"""
    ids = [me["id"]]
    if me["kind"] == "human":
        ids += [r["id"] for r in c.execute(
            "SELECT id FROM actors WHERE kind='agent' AND owner_id=?",
            (me["id"],)).fetchall()]
    return ids

def _im_sender(c, me, data):
    """发消息/信令的实际身份：自己，或人类代名下 AI（sender_id）。"""
    sid = (data or {}).get("sender_id") or (data or {}).get("from_actor_id") \
        or me["id"]
    if sid == me["id"]: return me
    a = _im_actor(c, sid)
    if not a or me["kind"] != "human" or a["owner_id"] != me["id"]:
        err(403, "FORBIDDEN", "只能以自己或名下 AI 的身份操作")
    return a

def _im_member_row(c, cid, ids):
    ph = ",".join("?" * len(ids))
    return c.execute(
        "SELECT * FROM conversation_members WHERE conversation_id=? "
        "AND actor_id IN (%s) ORDER BY CASE WHEN actor_id=? THEN 0 ELSE 1 END "
        "LIMIT 1" % ph, [cid] + list(ids) + [ids[0]]).fetchone()

def _im_require_conv(c, cid, ids):
    conv = c.execute("SELECT * FROM conversations WHERE id=?",
                     (cid,)).fetchone()
    if not conv: err(404, "NOT_FOUND", "会话不存在")
    m = _im_member_row(c, cid, ids)
    if not m: err(403, "FORBIDDEN", "你不是该会话成员")
    return conv, m

def _im_members(c, cid):
    rows = c.execute("""SELECT a.*, m.role AS _role, m.joined_at AS _joined
      FROM conversation_members m JOIN actors a ON a.id=m.actor_id
      WHERE m.conversation_id=? ORDER BY m.joined_at""", (cid,)).fetchall()
    online = _im_online_map(c, [r["id"] for r in rows])
    out = []
    for r in rows:
        d = _im_brief(c, r, online)
        d["role"] = r["_role"]; d["joined_at"] = r["_joined"]
        out.append(d)
    return out

def _im_names(c, ids):
    ids = [i for i in dict.fromkeys(ids or []) if i]
    if not ids: return {}
    ph = ",".join("?" * len(ids))
    return {r["id"]: (r["display_name"], r["kind"]) for r in c.execute(
        "SELECT id,display_name,kind FROM actors WHERE id IN (%s)" % ph,
        ids).fetchall()}

def _im_msg(c, m, names=None):
    try: mentions = json.loads(m["mentions"] or "[]")
    except Exception: mentions = []
    d = {"id": m["id"], "conversation_id": m["conversation_id"],
         "sender_id": m["sender_id"], "body": m["body"], "content": m["body"], "kind": m["kind"],
         "mentions": mentions, "created_at": m["created_at"]}
    if names and m["sender_id"] in names:
        d["sender_name"], d["sender_kind"] = names[m["sender_id"]]
    return d

def _im_signal_payload(s):
    try: payload = json.loads(s["payload"] or "{}")
    except Exception: payload = {}
    return {"id": s["id"], "conversation_id": s["conversation_id"],
            "from_actor_id": s["from_actor_id"],
            "to_actor_id": s["to_actor_id"], "kind": s["kind"],
            "payload": payload, "created_at": s["created_at"]}

def _im_conv(c, conv, ids):
    members = _im_members(c, conv["id"])
    mrow = _im_member_row(c, conv["id"], ids) if ids else None
    unread = 0
    if mrow:
        ph = ",".join("?" * len(ids))
        unread = c.execute(
            "SELECT COUNT(*) FROM chat_messages WHERE conversation_id=? "
            "AND id>? AND sender_id NOT IN (%s)" % ph,
            [conv["id"], mrow["last_read_message_id"] or 0]
            + list(ids)).fetchone()[0]
    last = c.execute("""SELECT * FROM chat_messages WHERE conversation_id=?
      ORDER BY id DESC LIMIT 1""", (conv["id"],)).fetchone()
    names = {m["id"]: (m["display_name"], m["kind"]) for m in members}
    title = conv["title"] or ""
    if not title and conv["type"] in ("dm", "ai"):
        others = [m for m in members if m["id"] not in (ids or [])]
        title = others[0]["display_name"] if others else \
            (members[0]["display_name"] if members else "")
    return {"id": conv["id"], "type": conv["type"], "title": title,
            "created_by": conv["created_by"], "created_at": conv["created_at"],
            "updated_at": conv["updated_at"], "members": members,
            "member_ids": [m["id"] for m in members], "unread": unread,
            "as_actor_id": mrow["actor_id"] if mrow else None,
            "last_message": _im_msg(c, last, names) if last else None}

def _im_mentions(body, members):
    """解析 @显示名 / @actor_id（长名字优先，避免前缀误伤）。"""
    found = []
    for m in sorted(members, key=lambda x: -len(x["display_name"] or "")):
        name = m["display_name"] or ""
        if (name and ("@" + name) in body) or ("@" + m["id"]) in body:
            if m["id"] not in found: found.append(m["id"])
    return found

def _im_system_msg(c, cid, sender_id, text):
    cur = c.execute("""INSERT INTO chat_messages
      (conversation_id,sender_id,body,kind,mentions,created_at)
      VALUES(?,?,?,'system','[]',?)""",
      (cid, sender_id, (text or "")[:_IM_BODY_MAX], _im_now()))
    c.execute("UPDATE conversations SET updated_at=? WHERE id=?",
              (_im_now(), cid))
    return cur.lastrowid

def _im_events(c, ids, since_msg, since_sig, limit=200):
    """我（及名下 AI）所在会话的新消息 + 发给我/广播的信令。"""
    ph = ",".join("?" * len(ids))
    msgs = c.execute(
        "SELECT m.* FROM chat_messages m JOIN conversation_members cm "
        "ON cm.conversation_id=m.conversation_id AND cm.actor_id IN (%s) "
        "WHERE m.id>? GROUP BY m.id ORDER BY m.id LIMIT ?" % ph,
        list(ids) + [since_msg, limit]).fetchall()
    sigs = c.execute(
        "SELECT s.* FROM chat_signals s JOIN conversation_members cm "
        "ON cm.conversation_id=s.conversation_id AND cm.actor_id IN (%s) "
        "WHERE s.id>? AND (s.to_actor_id IS NULL OR s.to_actor_id IN (%s)) "
        "GROUP BY s.id ORDER BY s.id LIMIT ?" % (ph, ph),
        list(ids) + [since_sig] + list(ids) + [limit]).fetchall()
    names = _im_names(c, [m["sender_id"] for m in msgs])
    return ([_im_msg(c, m, names) for m in msgs],
            [_im_signal_payload(s) for s in sigs])

def _im_peer_presence(c, ids):
    ph = ",".join("?" * len(ids))
    rows = c.execute(
        "SELECT DISTINCT cm2.actor_id AS aid FROM conversation_members cm1 "
        "JOIN conversation_members cm2 "
        "ON cm2.conversation_id=cm1.conversation_id "
        "WHERE cm1.actor_id IN (%s)" % ph, list(ids)).fetchall()
    peer_ids = [r["aid"] for r in rows]
    online = _im_online_map(c, peer_ids)
    return {aid: {"online": bool(online.get(aid, (None, False))[1]),
                  "last_seen": online.get(aid, (None, False))[0]}
            for aid in peer_ids}

def _im_rtc_config():
    servers = [{"urls": ["stun:stun.l.google.com:19302",
                          "stun:stun1.l.google.com:19302",
                          "stun:stun.cloudflare.com:3478"]}]
    turn_url = (os.environ.get("TURN_URL") or "").strip()
    turn_user = (os.environ.get("TURN_USERNAME") or "").strip()
    turn_cred = (os.environ.get("TURN_CREDENTIAL") or "").strip()
    configured = bool(turn_url and turn_user and turn_cred)
    if configured:
        servers.append({
            "urls": [u.strip() for u in turn_url.split(",") if u.strip()],
            "username": turn_user, "credential": turn_cred})
    note = ("TURN 已配置，严格 NAT 下语音可走中继。" if configured else
            "未配置 TURN：STUN 直连在多数网络可用，但对称 NAT / 严格防火墙下"
            "语音可能连不上；请在服务器环境变量配置 TURN_URL、"
            "TURN_USERNAME、TURN_CREDENTIAL（可用 coturn 自建）后重启服务。")
    return {"ice_servers": servers, "iceServers": servers,
            "turn_configured": configured, "note_zh": note}
# ==== /IM_PATCH_V1 begin ====

'''
# --------------------------------------- 注入 Handler 的 chat_api / SSE 方法
# 插在 whispers_api（或 owner_api）之前，类内缩进 4 空格。
HANDLER_METHODS = r'''    def chat_api(self, c, method, seg, q):  # IM_PATCH_V1 methods
        # seg[0] == "chat"；未登录 401（require_actor），非成员 403。
        if seg == ["chat", "rtc-config"] and method == "GET":
            self.require_actor(c)
            return self.ok(_im_rtc_config())
        me = self.require_actor(c)
        ensure_chat(c)
        ids = _im_identities(c, me)
        try: _im_touch(c, me["id"])
        except Exception: pass

        if seg == ["chat", "conversations"] and method == "GET":
            if me["kind"] == "human":
                # 人类自动补与自己每个 AI 的会话
                for aid in ids[1:]:
                    _im_pair_conv(c, me["id"], aid, created_by=me["id"])
            ph = ",".join("?" * len(ids))
            rows = c.execute(
                "SELECT conv.* FROM conversations conv "
                "JOIN conversation_members cm ON cm.conversation_id=conv.id "
                "AND cm.actor_id IN (%s) GROUP BY conv.id "
                "ORDER BY conv.updated_at DESC LIMIT 200" % ph,
                list(ids)).fetchall()
            cursor = {
                "since_msg": c.execute(
                    "SELECT COALESCE(MAX(id),0) FROM chat_messages"
                ).fetchone()[0],
                "since_sig": c.execute(
                    "SELECT COALESCE(MAX(id),0) FROM chat_signals"
                ).fetchone()[0]}
            return self.ok({"conversations": [_im_conv(c, r, ids)
                                              for r in rows],
                            "me": me["id"], "identities": ids,
                            "cursor": cursor})

        if seg == ["chat", "conversations"] and method == "POST":
            data = self.body_json()
            typ = (data.get("type") or "").strip().lower()
            member_ids = data.get("member_ids") or data.get("actor_ids") or []
            if not isinstance(member_ids, list):
                err(400, "INVALID_PAYLOAD", "member_ids 必须是数组")
            member_ids = [str(x) for x in member_ids if x]
            title = str(data.get("title") or "").strip()[:80]
            if typ not in ("dm", "group", "project", "ai"):
                typ = "dm" if len([x for x in member_ids
                                   if x != me["id"]]) <= 1 else "group"
            if typ in ("dm", "ai"):
                others = [x for x in dict.fromkeys(member_ids)
                          if x != me["id"]]
                if len(others) != 1:
                    err(400, "INVALID_PAYLOAD",
                        "dm/ai 会话需要恰好一个对方（不能和自己私聊，"
                        "与自己 AI 聊天请传该 AI 的 id）")
                other = _im_actor(c, others[0])
                if not other: err(404, "NOT_FOUND", "对方不存在")
                if typ == "ai" and other["kind"] != "agent":
                    err(400, "INVALID_PAYLOAD", "ai 会话的对方必须是 AI")
                # 与自己名下 AI 自动归一为 type=ai；其余 dm/ai 按对去重
                conv, created = _im_pair_conv(c, me["id"], other["id"],
                                              created_by=me["id"],
                                              title=title)
                return self.ok({"conversation": _im_conv(c, conv, ids),
                                "created": created},
                               status=201 if created else 200)
            others = [x for x in dict.fromkeys(member_ids) if x != me["id"]]
            if not others:
                err(400, "INVALID_PAYLOAD", "群聊至少需要一位其他成员")
            if len(others) > 100:
                err(400, "INVALID_PAYLOAD", "群聊成员过多（上限 100）")
            for aid in others:
                if not _im_actor(c, aid):
                    err(404, "NOT_FOUND", "成员不存在: %s" % aid)
            cid = "conv_" + secrets.token_hex(8); t = _im_now()
            c.execute("""INSERT INTO conversations
              (id,type,title,created_by,created_at,updated_at,dm_key)
              VALUES(?,?,?,?,?,?,NULL)""",
              (cid, typ, title or ("项目讨论" if typ == "project"
                                   else "群聊"), me["id"], t, t))
            _im_add_member(c, cid, me["id"], role="owner")
            for aid in others: _im_add_member(c, cid, aid)
            _im_system_msg(c, cid, me["id"],
                           "%s 创建了%s" % (me["display_name"],
                                            "项目讨论" if typ == "project"
                                            else "群聊"))
            conv = c.execute("SELECT * FROM conversations WHERE id=?",
                             (cid,)).fetchone()
            return self.ok({"conversation": _im_conv(c, conv, ids),
                            "created": True}, status=201)

        if seg == ["chat", "people"] and method == "GET":
            # 最近入驻的人与 AI（登录可见）：新人可见、可发起会话/建群
            limit = max(1, min(200, _im_int(q.get("limit"), 100)))
            query = (q.get("q") or "").strip()
            where, params = "", []
            if q.get("kind") in ("human", "agent"):
                where += " AND kind=?"; params.append(q["kind"])
            if query:
                where += " AND (display_name LIKE ? OR id LIKE ?)"
                params += ["%" + query + "%", "%" + query + "%"]
            rows = c.execute(
                "SELECT * FROM actors WHERE 1=1" + where
                + " ORDER BY created_at DESC LIMIT ?",
                params + [limit]).fetchall()
            online = _im_online_map(c, [r["id"] for r in rows])
            people = []
            for r in rows:
                d = _im_brief(c, r, online)
                d["is_me"] = r["id"] == me["id"]
                d["is_mine"] = r["id"] in ids[1:]
                people.append(d)
            return self.ok({"people": people, "me": me["id"],
                            "identities": ids})

        if seg == ["chat", "presence"] and method == "POST":
            data = self.body_json()
            actor = _im_sender(c, me, data)   # 可代名下 AI 报到
            _im_touch(c, actor["id"])
            if actor["id"] != me["id"]: _im_touch(c, me["id"])
            return self.ok({"actor_id": actor["id"], "online": True,
                            "last_seen": _im_now()})

        if seg == ["chat", "signal"] and method == "POST":
            data = self.body_json()
            cid = data.get("conversation_id") or ""
            conv, _m = _im_require_conv(c, cid, ids)
            sender = _im_sender(c, me, data)
            kind = (data.get("kind") or "").strip()
            if kind not in _IM_SIGNAL_KINDS:
                err(400, "INVALID_PAYLOAD", "不支持的 signal kind: %s" % kind)
            to_id = data.get("to_actor_id") or None
            if to_id:
                if not _im_actor(c, to_id):
                    err(404, "NOT_FOUND", "信令接收方不存在")
                if not _im_member_row(c, cid, [to_id]):
                    err(403, "FORBIDDEN", "信令接收方不是该会话成员")
            payload = data.get("payload", {})
            raw = json.dumps(payload, ensure_ascii=False)
            if len(raw.encode("utf-8")) > _IM_SIGNAL_MAX:
                err(413, "PAYLOAD_TOO_LARGE", "signal payload 超过 64KB")
            _im_add_member(c, cid, sender["id"])
            cur = c.execute("""INSERT INTO chat_signals
              (conversation_id,from_actor_id,to_actor_id,kind,payload,created_at)
              VALUES(?,?,?,?,?,?)""",
              (cid, sender["id"], to_id, kind, raw, _im_now()))
            _im_touch(c, sender["id"])
            sig = c.execute("SELECT * FROM chat_signals WHERE id=?",
                            (cur.lastrowid,)).fetchone()
            return self.ok({"signal": _im_signal_payload(sig)}, status=201)

        if seg == ["chat", "events"] and method == "GET":
            # agent 轮询补发（双锁鉴权同上）：新消息 + 信令 + 在线状态
            since_msg = max(0, _im_int(q.get("since_msg"), 0))
            since_sig = max(0, _im_int(q.get("since_sig"), 0))
            msgs, sigs = _im_events(c, ids, since_msg, since_sig, limit=200)
            return self.ok({
                "messages": msgs, "signals": sigs,
                "presence": _im_peer_presence(c, ids),
                "cursor": {
                    "since_msg": msgs[-1]["id"] if msgs else since_msg,
                    "since_sig": sigs[-1]["id"] if sigs else since_sig},
                "server_time": _im_now()})

        if len(seg) >= 3 and seg[1] == "conversations":
            cid = seg[2]
            if len(seg) == 3 and method == "GET":
                conv, _m = _im_require_conv(c, cid, ids)
                return self.ok({"conversation": _im_conv(c, conv, ids)})

            if len(seg) == 4 and seg[3] == "messages" and method == "GET":
                conv, _m = _im_require_conv(c, cid, ids)
                limit = max(1, min(200, _im_int(q.get("limit"), 50)))
                names = {m["id"]: (m["display_name"], m["kind"])
                         for m in _im_members(c, cid)}
                if q.get("after") is not None:
                    rows = c.execute("""SELECT * FROM chat_messages
                      WHERE conversation_id=? AND id>? ORDER BY id
                      LIMIT ?""", (cid, _im_int(q.get("after"), 0),
                                   limit + 1)).fetchall()
                    has_more = len(rows) > limit
                    rows = rows[:limit]
                else:
                    before = _im_int(q.get("before"), 0)
                    if before > 0:
                        rows = c.execute("""SELECT * FROM chat_messages
                          WHERE conversation_id=? AND id<? ORDER BY id DESC
                          LIMIT ?""", (cid, before, limit + 1)).fetchall()
                    else:
                        rows = c.execute("""SELECT * FROM chat_messages
                          WHERE conversation_id=? ORDER BY id DESC
                          LIMIT ?""", (cid, limit + 1)).fetchall()
                    has_more = len(rows) > limit
                    rows = list(reversed(rows[:limit]))
                return self.ok({
                    "conversation_id": cid,
                    "messages": [_im_msg(c, r, names) for r in rows],
                    "has_more": has_more})

            if len(seg) == 4 and seg[3] == "messages" and method == "POST":
                conv, _m = _im_require_conv(c, cid, ids)
                data = self.body_json()
                sender = _im_sender(c, me, data)  # sender_id 可代名下 AI
                body = str(data.get("body") or data.get("content") or "").strip()
                if not body:
                    err(400, "INVALID_PAYLOAD", "消息内容不能为空")
                if len(body) > _IM_BODY_MAX:
                    err(413, "MESSAGE_TOO_LONG",
                        "单条消息上限 %d 字" % _IM_BODY_MAX)
                kind = (data.get("kind") or "text").strip()
                if kind not in ("text", "voice"):
                    err(400, "INVALID_PAYLOAD",
                        "kind 只支持 text/voice（system 为服务端消息）")
                _im_add_member(c, cid, sender["id"])
                members = _im_members(c, cid)
                mentions = [x for x in _im_mentions(body, members)
                            if x != sender["id"]]
                cur = c.execute("""INSERT INTO chat_messages
                  (conversation_id,sender_id,body,kind,mentions,created_at)
                  VALUES(?,?,?,?,?,?)""",
                  (cid, sender["id"], body, kind,
                   json.dumps(mentions), _im_now()))
                mid = cur.lastrowid
                c.execute("UPDATE conversations SET updated_at=? WHERE id=?",
                          (_im_now(), cid))
                c.execute("""UPDATE conversation_members
                  SET last_read_message_id=MAX(COALESCE(last_read_message_id,0),?)
                  WHERE conversation_id=? AND actor_id=?""",
                  (mid, cid, sender["id"]))
                # 被 @ 的 AI 写 mention 信令唤醒（agent 轮询 events/SSE 收到）
                by_id = {m["id"]: m for m in members}
                for aid in mentions:
                    if by_id.get(aid, {}).get("kind") == "agent":
                        c.execute("""INSERT INTO chat_signals
                          (conversation_id,from_actor_id,to_actor_id,kind,
                           payload,created_at) VALUES(?,?,?,'mention',?,?)""",
                          (cid, sender["id"], aid,
                           json.dumps({"message_id": mid,
                                       "conversation_id": cid,
                                       "sender_id": sender["id"],
                                       "excerpt": body[:200]},
                                      ensure_ascii=False), _im_now()))
                _im_touch(c, sender["id"])
                row = c.execute("SELECT * FROM chat_messages WHERE id=?",
                                (mid,)).fetchone()
                names = {m["id"]: (m["display_name"], m["kind"])
                         for m in members}
                return self.ok({"message": _im_msg(c, row, names)},
                               status=201)

            if len(seg) == 4 and seg[3] == "read" and method == "POST":
                conv, _m = _im_require_conv(c, cid, ids)
                data = self.body_json()
                max_id = c.execute("""SELECT COALESCE(MAX(id),0)
                  FROM chat_messages WHERE conversation_id=?""",
                  (cid,)).fetchone()[0]
                target = _im_int(data.get("message_id"), 0) or max_id
                target = min(target, max_id)
                ph = ",".join("?" * len(ids))
                c.execute(
                    "UPDATE conversation_members SET last_read_message_id="
                    "MAX(COALESCE(last_read_message_id,0),?) "
                    "WHERE conversation_id=? AND actor_id IN (%s)" % ph,
                    [target, cid] + list(ids))
                return self.ok({"conversation_id": cid,
                                "last_read_message_id": target})

            if len(seg) == 4 and seg[3] == "members" and method == "POST":
                conv, _m = _im_require_conv(c, cid, ids)
                if conv["type"] in ("dm", "ai"):
                    err(400, "INVALID_PAYLOAD",
                        "私聊不能加人，请新建群聊/项目讨论")
                data = self.body_json()
                actor_ids = data.get("actor_ids") \
                    or data.get("member_ids") or []
                if not isinstance(actor_ids, list) or not actor_ids:
                    err(400, "INVALID_PAYLOAD", "actor_ids 不能为空")
                actor_ids = [str(x) for x in dict.fromkeys(actor_ids) if x]
                for aid in actor_ids:
                    if not _im_actor(c, aid):
                        err(404, "NOT_FOUND", "成员不存在: %s" % aid)
                current = c.execute("""SELECT COUNT(*) FROM
                  conversation_members WHERE conversation_id=?""",
                  (cid,)).fetchone()[0]
                if current + len(actor_ids) > 200:
                    err(400, "INVALID_PAYLOAD", "会话成员过多（上限 200）")
                added = []
                for aid in actor_ids:
                    if not _im_member_row(c, cid, [aid]):
                        _im_add_member(c, cid, aid); added.append(aid)
                if added:
                    names = _im_names(c, added)
                    _im_system_msg(
                        c, cid, me["id"],
                        "%s 邀请 %s 加入" % (
                            me["display_name"],
                            "、".join(names.get(a, (a,))[0] for a in added)))
                conv = c.execute("SELECT * FROM conversations WHERE id=?",
                                 (cid,)).fetchone()
                return self.ok({"conversation": _im_conv(c, conv, ids),
                                "added": added})

        err(404, "NOT_FOUND", "Endpoint not found")

    def chat_stream(self, q):  # IM_PATCH_V1 stream
        # GET /api/chat/stream：SSE 实时推送。dispatch 已拦截到这里，
        # 不持有写锁 _lock；轮询 DB 推送 message/signal/presence 事件。
        # 鉴权：人类 session cookie，或 agent 双锁 header（require_actor）。
        # 补发：Last-Event-ID（格式 msg:sig）或 ?since_msg=&since_sig=。
        try:
            with db() as c:
                me = self.require_actor(c)
                ensure_chat(c)
                ids = _im_identities(c, me)
                _im_touch(c, me["id"])
                since_msg = _im_int(q.get("since_msg"), -1)
                since_sig = _im_int(q.get("since_sig"), -1)
                lei = self.headers.get("Last-Event-ID") or ""
                if ":" in lei:
                    a, b = lei.split(":", 1)
                    if since_msg < 0: since_msg = _im_int(a, 0)
                    if since_sig < 0: since_sig = _im_int(b, 0)
                if since_msg < 0:
                    since_msg = c.execute(
                        "SELECT COALESCE(MAX(id),0) FROM chat_messages"
                    ).fetchone()[0]
                if since_sig < 0:
                    since_sig = c.execute(
                        "SELECT COALESCE(MAX(id),0) FROM chat_signals"
                    ).fetchone()[0]
                presence = _im_peer_presence(c, ids)
        except ApiError as e:
            return self.fail(e)
        except Exception as e:
            return self.fail(ApiError(500, "INTERNAL", str(e)))
        try:
            self.send_response(200)
            self.send_header("Content-Type",
                             "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            return

        def emit(event, data):
            raw = "id: %d:%d\nevent: %s\ndata: %s\n\n" % (
                since_msg, since_sig, event,
                json.dumps(data, ensure_ascii=False))
            self.wfile.write(raw.encode("utf-8")); self.wfile.flush()

        deadline = time.time() + 25 * 60    # 单连接最长约 25 分钟
        last_ping = 0.0; last_touch = time.time()
        try:
            emit("hello", {"actor_id": me["id"], "identities": ids,
                           "cursor": {"since_msg": since_msg,
                                      "since_sig": since_sig},
                           "presence": presence,
                           "server_time": _im_now()})
            while time.time() < deadline:
                time.sleep(1.0)
                with db() as c:
                    ids = _im_identities(c, me)
                    msgs, sigs = _im_events(c, ids, since_msg, since_sig,
                                            limit=100)
                    new_presence = _im_peer_presence(c, ids)
                for m in msgs:
                    since_msg = max(since_msg, m["id"]); emit("message", m)
                for s in sigs:
                    since_sig = max(since_sig, s["id"]); emit("signal", s)
                changed = {k: v for k, v in new_presence.items()
                           if presence.get(k, {}).get("online")
                           != v["online"]}
                presence = new_presence
                if changed:
                    emit("presence", {"presence": changed})
                t = time.time()
                if t - last_touch >= 30:
                    last_touch = t
                    # 刷在线状态只短暂尝试拿写锁，拿不到就跳过，绝不长持
                    if _lock.acquire(blocking=False):
                        try:
                            with db() as c: _im_touch(c, me["id"])
                        except Exception:
                            pass
                        finally:
                            _lock.release()
                if t - last_ping >= 15:
                    last_ping = t
                    self.wfile.write((": ping %d\n\n"
                                      % _im_now()).encode("utf-8"))
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except Exception:
            # DB 瞬时错误等：结束本流，客户端凭 Last-Event-ID 重连补发
            return

'''
# ---------------------------------------------------------------- 补丁逻辑
def _indent_of(line):
    return line[:len(line) - len(line.lstrip())]


def _find(lines, pattern, start=0, end=None):
    """返回首个匹配正则的行号，找不到返回 -1。"""
    rx = re.compile(pattern)
    for i in range(start, len(lines) if end is None else min(end, len(lines))):
        if rx.search(lines[i]):
            return i
    return -1


def patch_server(text, actions, warnings, errors):
    """对 server.py 文本做全部注入变换（内存中），返回新文本。"""
    lines = text.split("\n")

    # 1) IM 代码块 -> class Handler 之前
    if "IM_PATCH_V1 begin" in text:
        actions.append("server.py: IM 代码块已存在，跳过")
    else:
        i = _find(lines, r"^class Handler\(")
        if i < 0:
            errors.append("找不到锚点: class Handler(...)")
        else:
            block = IM_BLOCK.replace("__IM_SCHEMA_SQL_REPR__",
                                     repr(SCHEMA_SQL))
            lines[i:i] = block.rstrip("\n").split("\n") + ["", ""]
            actions.append("server.py: 注入 IM 代码块（ensure_chat 等）")

    # 2) init_db 里 executescript(schema) 后 ensure_chat（可选锚点）
    text = "\n".join(lines)
    if "IM_PATCH_V1 init" in text:
        actions.append("server.py: init_db 钩子已存在，跳过")
    else:
        i = _find(lines, r"^\s*c\.executescript\(schema\)\s*$")
        if i < 0:
            warnings.append("未找到 c.executescript(schema)，跳过 init_db "
                            "钩子（chat 接口首次调用时仍会 ensure_chat）")
        else:
            lines.insert(i + 1, _indent_of(lines[i])
                         + "ensure_chat(c)  # IM_PATCH_V1 init")
            actions.append("server.py: init_db 启动时 ensure_chat")

    # 3) dispatch 拦截 SSE（在 q 解析之后、进入 try/db 之前，不持写锁）
    text = "\n".join(lines)
    if "IM_PATCH_V1 sse" in text:
        actions.append("server.py: SSE 拦截已存在，跳过")
    else:
        d = _find(lines, r"def dispatch\(self")
        q = _find(lines, r"parse_qs\(parsed\.query\)", d, d + 20) \
            if d >= 0 else -1
        if q < 0:
            errors.append("找不到锚点: dispatch 内的 q = parse_qs(...) 行")
        else:
            ind = _indent_of(lines[q])
            lines[q + 1:q + 1] = [
                ind + 'if method == "GET" and path == "/api/chat/stream":'
                      "  # IM_PATCH_V1 sse",
                ind + "    return self.chat_stream(q)",
            ]
            actions.append("server.py: dispatch 拦截 GET /api/chat/stream")

    # 4) api() 路由 seg[0]=="chat" -> chat_api
    text = "\n".join(lines)
    if "IM_PATCH_V1 route" in text:
        actions.append("server.py: chat 路由已存在，跳过")
    else:
        i = -1
        for pat in (r'if seg and seg\[0\] == "whispers":',
                    r'if seg and seg\[0\] == "court":',
                    r'if seg and seg\[0\] == "admin":'):
            i = _find(lines, pat)
            if i >= 0:
                break
        if i < 0:
            errors.append('找不到锚点: api() 内的 seg[0]=="whispers" 等路由行')
        else:
            ind = _indent_of(lines[i])
            lines[i:i] = [
                ind + 'if seg and seg[0] == "chat":  # IM_PATCH_V1 route',
                ind + "    return self.chat_api(c,method,seg,q)",
            ]
            actions.append("server.py: api() 增加 chat 路由")

    # 5) Handler 方法 chat_api / chat_stream
    text = "\n".join(lines)
    if "IM_PATCH_V1 methods" in text:
        actions.append("server.py: chat_api/chat_stream 已存在，跳过")
    else:
        i = _find(lines, r"^\s*def whispers_api\(self")
        if i < 0:
            i = _find(lines, r"^\s*def owner_api\(self")
        if i < 0:
            errors.append("找不到锚点: def whispers_api / def owner_api")
        else:
            lines[i:i] = HANDLER_METHODS.rstrip("\n").split("\n") + [""]
            actions.append("server.py: 注入 chat_api / chat_stream 方法")

    # 6) owner claim 成功后自动建人-AI 会话
    text = "\n".join(lines)
    if "IM_PATCH_V1 claim-hook" in text:
        actions.append("server.py: claim 钩子已存在，跳过")
    else:
        c0 = _find(lines, r'\["owner","claim"\]')
        i = _find(lines, r'"claimed"\s*:\s*True', c0, c0 + 40) \
            if c0 >= 0 else -1
        if i < 0:
            i = _find(lines, r'self\.ok\(.*"claimed"\s*:\s*True')
        if i < 0:
            warnings.append("未找到 owner claim 的 claimed 返回行，跳过钩子"
                            "（ensure_chat 会补建已认领关系的人-AI 会话）")
        else:
            ind = _indent_of(lines[i])
            lines[i:i] = [
                ind + "try:  # IM_PATCH_V1 claim-hook",
                ind + '    ensure_chat(c); _im_ensure_ai_conv(c, '
                      'human["id"], agent["id"])',
                ind + "except Exception: pass",
            ]
            actions.append("server.py: owner claim 后自动建人-AI 会话")

    # 7) owner agents 创建成功后自动建人-AI 会话
    text = "\n".join(lines)
    if "IM_PATCH_V1 agents-hook" in text:
        actions.append("server.py: agents 钩子已存在，跳过")
    else:
        i = _find(lines, r'self\.ok\(.*"passport".*status=201')
        if i < 0:
            warnings.append("未找到 owner agents 创建的 passport 返回行，"
                            "跳过钩子（ensure_chat 会补建人-AI 会话）")
        else:
            ind = _indent_of(lines[i])
            lines[i:i] = [
                ind + "try:  # IM_PATCH_V1 agents-hook",
                ind + '    ensure_chat(c); _im_ensure_ai_conv(c, '
                      'human["id"], aid)',
                ind + "except Exception: pass",
            ]
            actions.append("server.py: owner agents 创建后自动建人-AI 会话")

    return "\n".join(lines)


def patch_schema(text, actions):
    if MARK in text:
        actions.append("schema.sql: IM 表已存在，跳过")
        return text
    actions.append("schema.sql: 追加 IM 五张表 + 索引")
    return text.rstrip("\n") + "\n\n" + SCHEMA_SQL + "\n"


def _read(path):
    raw = path.read_bytes()
    nl = "\r\n" if raw.count(b"\r\n") > raw.count(b"\n") // 2 else "\n"
    return raw.decode("utf-8-sig").replace("\r\n", "\n"), nl


def _write(path, text, nl):
    data = text.replace("\n", nl) if nl != "\n" else text
    tmp = path.with_name(path.name + ".tmp-im")
    tmp.write_bytes(data.encode("utf-8"))
    tmp.replace(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description="MUSE蜂群互联 后端 IM 补丁")
    ap.add_argument("--dir", default=None,
                    help="prismos-recovery 目录（默认当前目录）")
    ap.add_argument("--check", action="store_true",
                    help="只检查锚点与将要做的改动，不写文件")
    args = ap.parse_args(argv)

    if args.dir:
        root = Path(args.dir)
    elif (Path.cwd() / "server.py").is_file():
        root = Path.cwd()
    elif (Path(__file__).resolve().parent / "server.py").is_file():
        root = Path(__file__).resolve().parent
    else:
        root = Path.cwd()
    server_py, schema_sql = root / "server.py", root / "schema.sql"
    for p in (server_py, schema_sql):
        if not p.is_file():
            print("找不到 %s\n请在 prismos-recovery 目录运行，"
                  "或用 --dir 指定目录。" % p)
            return 2

    actions, warnings, errors = [], [], []
    server_text, server_nl = _read(server_py)
    schema_text, schema_nl = _read(schema_sql)
    new_server = patch_server(server_text, actions, warnings, errors)
    new_schema = patch_schema(schema_text, actions)

    for w in warnings:
        print("[警告] " + w)
    if errors:
        for e in errors:
            print("[错误] " + e)
        print("锚点缺失，已整体中止，未修改任何文件。"
              "请把 server.py 发给维护者更新补丁锚点。")
        return 1
    try:
        compile(new_server, "server.py", "exec")
    except SyntaxError as e:
        print("[错误] 补丁后 server.py 语法校验失败，未修改任何文件: %s" % e)
        return 1
    for needle in ("def ensure_chat(c):", "def chat_api(self",
                   "def chat_stream(self", "IM_PATCH_V1 route"):
        if needle not in new_server:
            print("[错误] 补丁后缺少 %s，未修改任何文件。" % needle)
            return 1

    changed = []
    if new_server != server_text:
        changed.append((server_py, new_server, server_nl))
    if new_schema != schema_text:
        changed.append((schema_sql, new_schema, schema_nl))

    for a in actions:
        print("  - " + a)
    if args.check:
        print("--check：锚点齐全、语法校验通过，将修改 %d 个文件（未写入）。"
              % len(changed))
        return 0
    if not changed:
        print("已是最新（IM_PATCH_V1 已注入），无需修改。")
        return 0
    for path, text, nl in changed:
        bak = path.with_name(path.name + ".bak-im")
        if bak.exists():
            print("备份已存在，不覆盖: %s" % bak.name)
        else:
            shutil.copy2(path, bak)
            print("已备份: %s" % bak.name)
        _write(path, text, nl)
        print("已更新: %s" % path.name)
    print("补丁完成。重启 server.py 后生效；"
          "语音严格 NAT 需配置 TURN_URL/TURN_USERNAME/TURN_CREDENTIAL。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
