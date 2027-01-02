# INBOX_PATCH_V1 后台收件箱: 需求/行动卡/留言管理 + 待处理提醒 + 任务单权限与脱敏
import os, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
os.chdir(r"D:\MUSE\prismos-recovery")

def patch(fn, pairs):
    s = open(fn, encoding="utf-8").read()
    if "INBOX_PATCH_V1" in s and fn != "inbox_patch.py":
        print(fn, "already patched"); return
    orig = s
    for old, new in pairs:
        if old not in s:
            print("ANCHOR MISS", fn, old[:90].replace("\n", "\\n")); sys.exit(1)
        s = s.replace(old, new, 1)
    shutil.copy(fn, fn + ".bak-inbox")
    open(fn, "w", encoding="utf-8").write(s)
    print(fn, "patched", len(orig), "->", len(s))

# ---------- server.py ----------
INBOX_HELPERS = '''
# INBOX_PATCH_V1 后台收件箱
def _jx_cols(c, table, cols):
    have = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
    for name, decl in cols.items():
        if name not in have:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
def inbox_counts(c):
    ensure_jiuxu(c)
    def one(sql, a=()):
        try: return c.execute(sql, a).fetchone()[0]
        except Exception: return 0
    today = today8()
    d = {
      "demands_pending": one("SELECT COUNT(*) FROM jiuxu_demands WHERE status='待核实'"),
      "demands_total": one("SELECT COUNT(*) FROM jiuxu_demands"),
      "tasks_open": one("SELECT COUNT(*) FROM jiuxu_tasks WHERE status IN ('进行中','退改中')"),
      "tasks_total": one("SELECT COUNT(*) FROM jiuxu_tasks"),
      "cards_total": one("SELECT COUNT(*) FROM jiuxu_action_cards"),
      "cards_today": one("SELECT COUNT(*) FROM jiuxu_action_cards WHERE date(created_at,'unixepoch','+8 hours')=?", (today,)),
      "wall_total": one("SELECT COUNT(*) FROM wall_notes WHERE deleted_at IS NULL"),
      "wall_today": one("SELECT COUNT(*) FROM wall_notes WHERE deleted_at IS NULL AND date(created_at,'unixepoch','+8 hours')=?", (today,)),
    }
    d["pending_total"] = d["demands_pending"] + d["tasks_open"] + d["cards_today"] + d["wall_today"]
    return d
def _jx_make_task(c, demand):
    """需求立单时生成任务单(已存在则复用), 返回 task id。"""
    old = c.execute("SELECT id FROM jiuxu_tasks WHERE demand_id=?", (demand["id"],)).fetchone()
    if old: return old[0]
    t = now()
    receipts = json.dumps([{"at": today8(), "text": "观象：需求核实通过，有效需求三标准齐全"}], ensure_ascii=False)
    cur = c.execute("""INSERT INTO jiuxu_tasks(code,demand_id,title,requester,created_by,ring_index,status,acceptance,receipts,created_at,updated_at)
      VALUES(?,?,?,?,?,1,'进行中',?,?,?,?)""",
      ("TK-" + (demand["code"] or "")[3:], demand["id"], demand["title"],
       demand["contact_name"] or "访客", demand["created_by"], demand["verifiable"], receipts, t, t))
    return cur.lastrowid
'''

ADMIN_INBOX = '''        # INBOX_PATCH_V1 收件箱: 需求线索 / 行动卡 / 留言 / 任务单(管理员全量)
        if len(seg) >= 3 and seg[:2] == ["admin", "inbox"]:
            ensure_jiuxu(c)
            sub = seg[2]
            if sub == "summary" and method == "GET":
                self.ok(inbox_counts(c)); return True
            if sub == "demands" and method == "GET":
                where, args = ["1=1"], []
                if q.get("status"): where.append("d.status=?"); args.append(q["status"])
                text = (q.get("q") or "").strip()
                if text:
                    where.append("(d.title LIKE ? ESCAPE '\\\\' OR d.code LIKE ? ESCAPE '\\\\' OR d.contact_name LIKE ? ESCAPE '\\\\' OR d.confirmer LIKE ? ESCAPE '\\\\')")
                    args += [_like(text)] * 4
                limit, offset = _admin_page(q)
                total = one(f"SELECT COUNT(*) FROM jiuxu_demands d WHERE {' AND '.join(where)}", args)
                rows = c.execute(f"""SELECT d.*,a.display_name AS creator_name FROM jiuxu_demands d
                  LEFT JOIN actors a ON a.id=d.created_by WHERE {' AND '.join(where)}
                  ORDER BY d.id DESC LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
                items = []
                for r in rows:
                    x = dict(r); x.pop("client_token", None)
                    tk = c.execute("SELECT id,code,status,ring_index FROM jiuxu_tasks WHERE demand_id=?", (x["id"],)).fetchone()
                    x["task"] = dict(tk) if tk else None
                    items.append(x)
                self.ok({"items": items, "total": total, "limit": limit, "offset": offset}); return True
            if sub == "demands" and len(seg) == 4 and seg[3].isdigit() and method in ("PATCH", "POST"):
                row = c.execute("SELECT * FROM jiuxu_demands WHERE id=?", (int(seg[3]),)).fetchone()
                if not row: err(404, "NOT_FOUND", "需求线索不存在")
                data = self.body_json(); status = data.get("status") or row["status"]
                flow = {"待核实": ["待核实", "已立单", "已关闭"],
                        "已立单": ["已立单", "已指派", "已关闭"],
                        "已指派": ["已指派", "已立单", "已关闭"],
                        "已关闭": ["已关闭", "待核实"]}
                if status not in flow.get(row["status"], [status]):
                    err(400, "BAD_TRANSITION", f"状态不能从「{row['status']}」直接到「{status}」")
                assignee = str(data.get("assignee") or row["assignee"] or "").strip()
                if status == "已指派" and not assignee:
                    err(400, "ASSIGNEE_REQUIRED", "指派时请填承接人")
                c.execute("UPDATE jiuxu_demands SET status=?,assignee=?,updated_at=? WHERE id=?",
                          (status, assignee or None, now(), int(seg[3])))
                row = c.execute("SELECT * FROM jiuxu_demands WHERE id=?", (int(seg[3]),)).fetchone()
                task_id = None
                if status in ("已立单", "已指派"):
                    task_id = _jx_make_task(c, row)
                    if status == "已指派":
                        aid = data.get("assignee_id") or (assignee if actor_row(c, assignee) else None)
                        c.execute("UPDATE jiuxu_tasks SET assignee=?,assignee_id=?,updated_at=? WHERE id=?",
                                  (assignee, aid, now(), task_id))
                x = dict(row); x.pop("client_token", None); x["task_id"] = task_id
                self.ok({"demand": x}); return True
            if sub == "demands" and len(seg) == 4 and seg[3].isdigit() and method == "DELETE":
                self.body_json()
                c.execute("UPDATE jiuxu_tasks SET demand_id=NULL WHERE demand_id=?", (int(seg[3]),))
                cur = c.execute("DELETE FROM jiuxu_demands WHERE id=?", (int(seg[3]),))
                if cur.rowcount == 0: err(404, "NOT_FOUND", "需求线索不存在")
                self.ok({"deleted": int(seg[3])}); return True
            if sub == "action-cards" and method == "GET":
                where, args = ["1=1"], []
                text = (q.get("q") or "").strip()
                if text:
                    where.append("(encounter LIKE ? ESCAPE '\\\\' OR found LIKE ? ESCAPE '\\\\' OR want LIKE ? ESCAPE '\\\\' OR change_note LIKE ? ESCAPE '\\\\')")
                    args += [_like(text)] * 4
                limit, offset = _admin_page(q)
                total = one(f"SELECT COUNT(*) FROM jiuxu_action_cards WHERE {' AND '.join(where)}", args)
                rows = c.execute(f"""SELECT k.*,a.display_name AS creator_name FROM jiuxu_action_cards k
                  LEFT JOIN actors a ON a.id=k.created_by WHERE {' AND '.join(where)}
                  ORDER BY k.id DESC LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
                self.ok({"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}); return True
            if sub == "action-cards" and len(seg) == 4 and seg[3].isdigit() and method == "DELETE":
                self.body_json()
                cur = c.execute("DELETE FROM jiuxu_action_cards WHERE id=?", (int(seg[3]),))
                if cur.rowcount == 0: err(404, "NOT_FOUND", "行动卡不存在")
                self.ok({"deleted": int(seg[3])}); return True
            if sub == "wall" and method == "GET":
                where, args = ["1=1"], []
                if q.get("include_deleted") not in ("1", "true", "yes"):
                    where.append("deleted_at IS NULL")
                text = (q.get("q") or "").strip()
                if text:
                    where.append("(title LIKE ? ESCAPE '\\\\' OR body LIKE ? ESCAPE '\\\\' OR display_name LIKE ? ESCAPE '\\\\' OR author_id LIKE ? ESCAPE '\\\\')")
                    args += [_like(text)] * 4
                limit, offset = _admin_page(q)
                total = one(f"SELECT COUNT(*) FROM wall_notes WHERE {' AND '.join(where)}", args)
                rows = c.execute(f"""SELECT id,author_id,display_name,emoji,title,body,tag,stamps_count,created_at,deleted_at
                  FROM wall_notes WHERE {' AND '.join(where)} ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                  args + [limit, offset]).fetchall()
                self.ok({"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}); return True
            if sub == "wall" and len(seg) == 4 and method == "DELETE":
                self.body_json()
                cur = c.execute("UPDATE wall_notes SET deleted_at=? WHERE id=? AND deleted_at IS NULL", (now(), seg[3]))
                if cur.rowcount == 0: err(404, "NOT_FOUND", "留言不存在或已删除")
                self.ok({"deleted": seg[3]}); return True
            if sub == "wall" and len(seg) == 5 and seg[4] == "restore" and method == "POST":
                self.body_json()
                cur = c.execute("UPDATE wall_notes SET deleted_at=NULL WHERE id=?", (seg[3],))
                if cur.rowcount == 0: err(404, "NOT_FOUND", "留言不存在")
                self.ok({"restored": seg[3]}); return True
            if sub == "tasks" and method == "GET":
                where, args = ["1=1"], []
                if q.get("status"): where.append("status=?"); args.append(q["status"])
                text = (q.get("q") or "").strip()
                if text:
                    where.append("(title LIKE ? ESCAPE '\\\\' OR code LIKE ? ESCAPE '\\\\' OR requester LIKE ? ESCAPE '\\\\' OR assignee LIKE ? ESCAPE '\\\\')")
                    args += [_like(text)] * 4
                limit, offset = _admin_page(q)
                total = one(f"SELECT COUNT(*) FROM jiuxu_tasks WHERE {' AND '.join(where)}", args)
                rows = c.execute(f"SELECT * FROM jiuxu_tasks WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT ? OFFSET ?",
                                 args + [limit, offset]).fetchall()
                items = []
                for r in rows:
                    x = dict(r); x["receipts"] = json.loads(x["receipts"] or "[]")
                    x["ring"] = JIUXU_RINGS[min(x["ring_index"], 8)]
                    items.append(x)
                self.ok({"items": items, "total": total, "limit": limit, "offset": offset, "rings": JIUXU_RINGS}); return True
            err(404, "NOT_FOUND", "Endpoint not found")
'''

patch("server.py", [
    # 1 helpers + columns migration
    ('''    CREATE TABLE IF NOT EXISTS jiuxu_action_cards(
      id INTEGER PRIMARY KEY AUTOINCREMENT, encounter TEXT, found TEXT,
      want TEXT, change_note TEXT, invite_state TEXT, created_by TEXT, created_at INTEGER);
    """)''',
     '''    CREATE TABLE IF NOT EXISTS jiuxu_action_cards(
      id INTEGER PRIMARY KEY AUTOINCREMENT, encounter TEXT, found TEXT,
      want TEXT, change_note TEXT, invite_state TEXT, created_by TEXT, created_at INTEGER);
    """)
    _jx_cols(c, "jiuxu_demands", {"assignee": "TEXT"})  # INBOX_PATCH_V1
    _jx_cols(c, "jiuxu_tasks", {"created_by": "TEXT", "assignee_id": "TEXT"})'''),
    ("def jiuxu_calendar():", INBOX_HELPERS + "\ndef jiuxu_calendar():"),
    # 2 admin inbox routes (insert at admin_api_v2 start, after one() def so one() usable)
    ('''        def one(sql, args=()):
            return c.execute(sql, args).fetchone()[0]''',
     '''        def one(sql, args=()):
            return c.execute(sql, args).fetchone()[0]
''' + ADMIN_INBOX),
    # 3 stats inbox counts
    ('''              "generated_at":now(),
            }''',
     '''              "generated_at":now(),
              "inbox":inbox_counts(c),  # INBOX_PATCH_V1 待处理计数
            }'''),
    # 4 public demands desensitize
    ('''                rows=[dict(r) for r in c.execute("SELECT id,code,title,q2,status,contact_name,created_at FROM jiuxu_demands ORDER BY id DESC LIMIT 50")]''',
     '''                rows=[dict(r) for r in c.execute("SELECT id,code,title,status,created_at FROM jiuxu_demands ORDER BY id DESC LIMIT 50")]  # INBOX_PATCH_V1 公开脱敏'''),
    # 5 task creation records creator
    ('''                    c.execute("""INSERT INTO jiuxu_tasks(code,demand_id,title,requester,ring_index,status,acceptance,receipts,created_at,updated_at)
                      VALUES(?,?,?,?,1,'进行中',?,?,?,?)""",("TK-"+code[3:],cur.lastrowid,title,b.get("contact_name") or "访客",b.get("verifiable"),receipts,t,t))''',
     '''                    c.execute("""INSERT INTO jiuxu_tasks(code,demand_id,title,requester,created_by,ring_index,status,acceptance,receipts,created_at,updated_at)
                      VALUES(?,?,?,?,?,1,'进行中',?,?,?,?)""",("TK-"+code[3:],cur.lastrowid,title,b.get("contact_name") or "访客",viewer["id"] if viewer else "guest",b.get("verifiable"),receipts,t,t))  # INBOX_PATCH_V1'''),
    # 6 public tasks desensitize
    ('''            items=[]
            for r in c.execute("SELECT * FROM jiuxu_tasks ORDER BY id DESC LIMIT 50"):
                d=dict(r); d["receipts"]=json.loads(d["receipts"] or "[]"); items.append(d)''',
     '''            items=[]  # INBOX_PATCH_V1 公开列表脱敏: 不露联系人/承接人/验收条件/材料范围
            for r in c.execute("SELECT id,code,title,ring_index,status,version,authorized,receipts,created_at,updated_at FROM jiuxu_tasks ORDER BY id DESC LIMIT 50"):
                d=dict(r); d["receipts"]=json.loads(d["receipts"] or "[]"); items.append(d)'''),
    # 7 advance permission
    ('''            row=c.execute("SELECT * FROM jiuxu_tasks WHERE id=?",(int(seg[2]),)).fetchone()
            if not row: err(404,"NOT_FOUND","任务单不存在")''',
     '''            row=c.execute("SELECT * FROM jiuxu_tasks WHERE id=?",(int(seg[2]),)).fetchone()
            if not row: err(404,"NOT_FOUND","任务单不存在")
            # INBOX_PATCH_V1 推进/验收/撤权: 须登录, 且为当事人(发起人/承接人)或管理员
            viewer=self.require_human(c)
            _dem=c.execute("SELECT created_by FROM jiuxu_demands WHERE id=?",(row["demand_id"],)).fetchone() if row["demand_id"] else None
            _parties={row["created_by"],row["assignee_id"],(_dem[0] if _dem else None)}
            if viewer["role"] not in ("master","deputy","moderator") and viewer["id"] not in _parties:
                err(403,"FORBIDDEN","只有任务单当事人或管理员可推进/验收/撤权")'''),
])

# ---------- frontend/js/app.js ----------
INBOX_JS = r'''
/* INBOX_PATCH_V1 后台收件箱 */
function inboxBadgeHtml(n) {
  return n > 0 ? ` <span style="display:inline-block;min-width:18px;padding:0 5px;border-radius:999px;color:#fff;font-size:11px;font-weight:700;text-align:center;background:linear-gradient(45deg,#feda75,#fa7e1e,#d62976,#962fbf,#4f5bd5);">${n}</span>` : '';
}
async function refreshAdminBadge() {
  try {
    const d = await adminApi('inbox/summary');
    const n = d.pending_total || 0;
    ['btnAdminPanel', 'btnAdminPanelConsole'].forEach((id) => {
      const b = $(id); if (b) b.innerHTML = '后台管理' + inboxBadgeHtml(n);
    });
    const tab = document.querySelector('[data-admin-tab="inbox"]');
    if (tab) tab.innerHTML = '收件箱' + inboxBadgeHtml(n);
    return d;
  } catch { return null; }
}
function inboxTime(ts) { return ts ? new Date(ts * 1000).toLocaleString('zh-CN', { hour12: false }) : '—'; }
async function renderAdminInbox(body, section = 'demands', q = '', offset = 0) {
  const limit = 20;
  const secs = [['demands', '需求线索'], ['tasks', '任务单'], ['cards', '行动卡'], ['wall', '留言']];
  const summary = await adminApi('inbox/summary').catch(() => ({}));
  const head = `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">${secs.map(([k, v]) =>
    `<button class="btn btn-sm${k === section ? ' active' : ''}" type="button" data-inbox-sec="${k}">${v}</button>`).join('')}
    <span class="meta-sub" style="align-self:center;">待核实需求 ${summary.demands_pending ?? 0} · 进行中任务单 ${summary.tasks_open ?? 0} · 今日行动卡 ${summary.cards_today ?? 0} · 今日留言 ${summary.wall_today ?? 0}</span></div>
    <div style="display:flex;gap:6px;margin-bottom:10px;">
      <input id="inboxQ" placeholder="搜索标题 / 编号 / 称呼 / 内容" value="${esc(q)}" style="flex:1;min-width:0;padding:7px 11px;border-radius:9px;border:1px solid var(--line-strong,#ccc);background:var(--surface,#fff);font-size:13px;" />
      <button class="btn btn-sm" type="button" id="inboxSearch">搜索</button>
    </div><div id="inboxList">加载中…</div>`;
  body.innerHTML = head;
  body.querySelectorAll('[data-inbox-sec]').forEach((b) => b.addEventListener('click', () => renderAdminInbox(body, b.dataset.inboxSec).catch((e) => { body.innerHTML = adminErrHtml(e); })));
  $('inboxSearch')?.addEventListener('click', () => renderAdminInbox(body, section, $('inboxQ')?.value.trim() || '', 0).catch((e) => { body.innerHTML = adminErrHtml(e); }));
  const list = $('inboxList');
  const pager = (total) => `<div style="display:flex;gap:6px;align-items:center;margin-top:10px;">
      <button class="btn btn-sm" type="button" data-inbox-page="-1" ${offset <= 0 ? 'disabled' : ''}>上一页</button>
      <span class="meta-sub">共 ${total} 条 · 第 ${Math.floor(offset / limit) + 1} 页</span>
      <button class="btn btn-sm" type="button" data-inbox-page="1" ${offset + limit >= total ? 'disabled' : ''}>下一页</button></div>`;
  const bindPager = (total) => list.querySelectorAll('[data-inbox-page]').forEach((b) => b.addEventListener('click', () =>
    renderAdminInbox(body, section, q, Math.max(0, offset + Number(b.dataset.inboxPage) * limit)).catch((e) => { body.innerHTML = adminErrHtml(e); })));
  const card = (inner) => `<div style="border:1px solid var(--line,#eee);border-radius:12px;padding:10px 12px;margin-bottom:8px;background:var(--surface,#fff);">${inner}</div>`;
  const tag = (t) => `<span style="display:inline-block;padding:1px 8px;border-radius:999px;border:1px solid var(--line-strong,#ddd);font-size:12px;margin-left:4px;">${esc(t)}</span>`;
  if (section === 'demands') {
    const d = await adminApi(`inbox/demands?limit=${limit}&offset=${offset}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
    const flow = { '待核实': ['待核实', '已立单', '已关闭'], '已立单': ['已立单', '已指派', '已关闭'], '已指派': ['已指派', '已立单', '已关闭'], '已关闭': ['已关闭', '待核实'] };
    list.innerHTML = (d.items.map((x) => card(`
      <div><strong>${esc(x.title)}</strong>${tag(x.status)}${tag(x.code)}${x.task ? tag('任务单 ' + x.task.code + ' · ' + x.task.status) : ''}
      <span class="meta-sub" style="float:right;">${inboxTime(x.created_at)}</span></div>
      <details style="margin-top:6px;"><summary style="cursor:pointer;">全字段详情</summary>
        <div class="meta-sub" style="white-space:pre-wrap;margin-top:6px;">称呼：${esc(x.contact_name || '—')}（${esc(x.creator_name || x.created_by || '访客')}）
最近一次怎么做的：${esc(x.q1 || '—')}
最耽误哪一步：${esc(x.q2 || '—')}
交给你什么就能继续：${esc(x.q3 || '—')}
真实发生：${x.real_happened ? '是' : '否'} · 确认人：${esc(x.confirmer || '—')} · 结果怎么验：${esc(x.verifiable || '—')}
承接人：${esc(x.assignee || '未指派')}</div></details>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;" data-inbox-demand="${x.id}">
        <select data-inbox-status>${(flow[x.status] || [x.status]).map((s) => `<option ${s === x.status ? 'selected' : ''}>${s}</option>`).join('')}</select>
        <input data-inbox-assignee placeholder="承接人（指派时填）" value="${esc(x.assignee || '')}" style="padding:6px 9px;border-radius:8px;border:1px solid var(--line-strong,#ccc);font-size:13px;" />
        <button class="btn btn-sm" type="button" data-inbox-save>保存流转</button>
        <button class="btn btn-danger btn-sm" type="button" data-inbox-del>删除</button>
      </div>`)).join('') || '<p class="meta-sub">暂无需求线索</p>') + pager(d.total);
    bindPager(d.total);
    list.querySelectorAll('[data-inbox-demand]').forEach((row) => {
      const id = row.dataset.inboxDemand;
      row.querySelector('[data-inbox-save]')?.addEventListener('click', async () => {
        try {
          await adminApi(`inbox/demands/${id}`, { method: 'PATCH', body: { status: row.querySelector('[data-inbox-status]').value, assignee: row.querySelector('[data-inbox-assignee]').value.trim() } });
          toast('已更新'); refreshAdminBadge(); renderAdminInbox(body, section, q, offset);
        } catch (e) { toast(e.message); }
      });
      row.querySelector('[data-inbox-del]')?.addEventListener('click', async () => {
        if (!confirm('确认删除这条需求线索？关联任务单保留。')) return;
        try { await adminApi(`inbox/demands/${id}`, { method: 'DELETE' }); toast('已删除'); refreshAdminBadge(); renderAdminInbox(body, section, q, offset); }
        catch (e) { toast(e.message); }
      });
    });
    return;
  }
  if (section === 'tasks') {
    const d = await adminApi(`inbox/tasks?limit=${limit}&offset=${offset}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
    list.innerHTML = (d.items.map((t) => card(`
      <div><strong>${esc(t.title)}</strong>${tag(t.code)}${tag(t.status)}${tag('当前环 · ' + (t.ring || ''))}${tag('v' + t.version)}
      <span class="meta-sub" style="float:right;">${inboxTime(t.created_at)}</span></div>
      <div class="meta-sub" style="white-space:pre-wrap;margin-top:6px;">发起人：${esc(t.requester || '—')} · 承接人：${esc(t.assignee || '未指派')} · 材料范围：${esc(t.material_scope || '获准材料')}
验收条件：${esc(t.acceptance || '—')}
回执：${(t.receipts || []).map((r) => esc(r.at) + ' ' + esc(r.text)).join('；') || '—'}</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;" data-inbox-task="${t.id}">
        ${[['next', '推进一环'], ['back', '回退一环'], ['return', '退改升版'], ['accept', '验收采用'], ['revoke', '撤权停办']].map(([a, v]) =>
          `<button class="btn btn-sm" type="button" data-inbox-act="${a}">${v}</button>`).join('')}
      </div>`)).join('') || '<p class="meta-sub">暂无任务单</p>') + pager(d.total);
    bindPager(d.total);
    list.querySelectorAll('[data-inbox-task]').forEach((row) => row.querySelectorAll('[data-inbox-act]').forEach((b) =>
      b.addEventListener('click', async () => {
        const payload = { action: b.dataset.inboxAct };
        if (payload.action === 'accept') payload.checklist = [true, true, true];
        if (payload.action === 'revoke' && !confirm('确认撤权停办这张任务单？')) return;
        try {
          const res = await fetch(`/api/jiuxu/tasks/${row.dataset.inboxTask}/advance`, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
          const j = await res.json();
          if (!res.ok || !j.ok) throw new Error(j.error?.message || res.statusText);
          toast('已处理'); refreshAdminBadge(); renderAdminInbox(body, section, q, offset);
        } catch (e) { toast(e.message); }
      })));
    return;
  }
  if (section === 'cards') {
    const d = await adminApi(`inbox/action-cards?limit=${limit}&offset=${offset}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
    list.innerHTML = (d.items.map((x) => card(`
      <div><strong>行动卡 #${x.id}</strong>${tag('邀请 · ' + (x.invite_state || '—'))}
      <span class="meta-sub" style="float:right;">${inboxTime(x.created_at)}</span></div>
      <div class="meta-sub" style="white-space:pre-wrap;margin-top:6px;">提交人：${esc(x.creator_name || x.created_by || '访客')}
遇到：${esc(x.encounter || '—')}
找到：${esc(x.found || '—')}
想做：${esc(x.want || '—')}
变化：${esc(x.change_note || '—')}</div>
      <div style="margin-top:8px;"><button class="btn btn-danger btn-sm" type="button" data-inbox-card-del="${x.id}">删除</button></div>`)).join('')
      || '<p class="meta-sub">暂无行动卡</p>') + pager(d.total);
    bindPager(d.total);
    list.querySelectorAll('[data-inbox-card-del]').forEach((b) => b.addEventListener('click', async () => {
      if (!confirm('确认删除这张行动卡？')) return;
      try { await adminApi(`inbox/action-cards/${b.dataset.inboxCardDel}`, { method: 'DELETE' }); toast('已删除'); renderAdminInbox(body, section, q, offset); }
      catch (e) { toast(e.message); }
    }));
    return;
  }
  const d = await adminApi(`inbox/wall?include_deleted=1&limit=${limit}&offset=${offset}${q ? `&q=${encodeURIComponent(q)}` : ''}`);
  list.innerHTML = (d.items.map((x) => card(`
    <div>${esc(x.emoji || '')} <strong>${esc(x.title || '（无题）')}</strong>${x.deleted_at ? tag('已删除') : tag('公开')}${x.tag ? tag(x.tag) : ''}
    <span class="meta-sub" style="float:right;">${inboxTime(x.created_at)}</span></div>
    <div class="meta-sub" style="white-space:pre-wrap;margin-top:6px;">${esc(x.display_name || x.author_id)}：${esc(x.body || '')}</div>
    <div style="margin-top:8px;">${x.deleted_at
      ? `<button class="btn btn-sm" type="button" data-inbox-wall-restore="${esc(x.id)}">恢复</button>`
      : `<button class="btn btn-danger btn-sm" type="button" data-inbox-wall-del="${esc(x.id)}">删除留言</button>`}</div>`)).join('')
    || '<p class="meta-sub">暂无留言</p>') + pager(d.total);
  bindPager(d.total);
  list.querySelectorAll('[data-inbox-wall-del]').forEach((b) => b.addEventListener('click', async () => {
    if (!confirm('确认删除这条留言？')) return;
    try { await adminApi(`inbox/wall/${encodeURIComponent(b.dataset.inboxWallDel)}`, { method: 'DELETE' }); toast('已删除'); renderAdminInbox(body, section, q, offset); }
    catch (e) { toast(e.message); }
  }));
  list.querySelectorAll('[data-inbox-wall-restore]').forEach((b) => b.addEventListener('click', async () => {
    try { await adminApi(`inbox/wall/${encodeURIComponent(b.dataset.inboxWallRestore)}/restore`, { method: 'POST', body: {} }); toast('已恢复'); renderAdminInbox(body, section, q, offset); }
    catch (e) { toast(e.message); }
  }));
}
'''

patch("frontend/js/app.js", [
    ('''        <button class="btn btn-sm" type="button" data-admin-tab="stats">概览</button>''',
     '''        <button class="btn btn-sm" type="button" data-admin-tab="stats">概览</button>
        <button class="btn btn-sm" type="button" data-admin-tab="inbox">收件箱</button>'''),
    ('''    if (tab === 'users') { await renderAdminUsers(body, ''); return; }''',
     '''    if (tab === 'inbox') { await renderAdminInbox(body); refreshAdminBadge(); return; }
    if (tab === 'users') { await renderAdminUsers(body, ''); return; }'''),
    ('''      const d = await adminApi('stats');''',
     '''      const d = await adminApi('stats');
      const ib = d.inbox || {};
      const banner = `<div style="border:1px solid var(--line,#eee);border-radius:12px;padding:10px 12px;margin-bottom:12px;background:linear-gradient(45deg,rgba(254,218,117,.18),rgba(214,41,118,.10),rgba(79,91,213,.12));">
        <strong>收件箱待处理 ${ib.pending_total ?? 0}</strong>
        <span class="meta-sub">待核实需求 ${ib.demands_pending ?? 0} · 进行中任务单 ${ib.tasks_open ?? 0} · 今日行动卡 ${ib.cards_today ?? 0} · 今日留言 ${ib.wall_today ?? 0}</span>
        <button class="btn btn-sm" type="button" data-admin-goto-inbox style="margin-left:8px;">去收件箱</button></div>`;
      setTimeout(() => document.querySelector('[data-admin-goto-inbox]')?.addEventListener('click', () => renderAdminTab('inbox')), 0);
      body.dataset.inboxBanner = banner;'''),
    ("      body.innerHTML = rows.length\n", "      body.innerHTML = banner + (rows.length\n"),
    ("        : `<pre style=\"white-space:pre-wrap;\">${esc(JSON.stringify(d, null, 2))}</pre>`;",
     "        : `<pre style=\"white-space:pre-wrap;\">${esc(JSON.stringify(d, null, 2))}</pre>`);"),
    ("function openAdminPanel() {", INBOX_JS + "\nfunction openAdminPanel() {"),
    ('''  ensureAdminModal();
  openModal('adminModal');
  renderAdminTab('stats');''',
     '''  ensureAdminModal();
  openModal('adminModal');
  refreshAdminBadge();
  renderAdminTab('stats');'''),
    ('''  if (btn) {
    btn.style.display = isAdmin ? '' : 'none';''',
     '''  if (btn) {
    btn.style.display = isAdmin ? '' : 'none';
    if (isAdmin && Date.now() - (state._inboxBadgeAt || 0) > 60000) { state._inboxBadgeAt = Date.now(); refreshAdminBadge(); }'''),
])

# ---------- frontend/js/jiuxu.js ----------
patch("frontend/js/jiuxu.js", [
    ("/* JIUXU_APP_PATCH_V2", "/* INBOX_PATCH_V1 JIUXU_APP_PATCH_V2"),
    ("""<span class="jx-tag">'+esc(x.code)+'</span><div class="jx-muted">'+esc(x.q2||'')+'</div></div>'""",
     """<span class="jx-tag">'+esc(x.code)+'</span></div>'"""),
    ("""退改升版。</p><div class="jx-list" id="jxTasks">""",
     """退改升版。推进/验收/撤权需登录，且为任务单当事人或管理员；公开列表不显示联系人与验收条件。</p><div class="jx-list" id="jxTasks">"""),
    ("""<div class="jx-muted">验收条件：'+esc(t.acceptance||'—')+' · 材料范围：'+esc(t.material_scope||'获准材料')+'</div>'+""",
     "'+"),
])
# ---------- index.html versions ----------
patch("frontend/index.html", [
    ("app.js?v=40-rename", "app.js?v=41-inbox"),
    ("jiuxu.js?v=3-rename", "jiuxu.js?v=4-inbox"),
    ("</head>", "<!-- INBOX_PATCH_V1 -->\n</head>"),
])
# index has no marker; add comment marker check bypass: patch() exits if marker present only
print("DONE")
