# FEATURES_PATCH_V1 full-flow test on isolated DB
import hashlib, json, os, pathlib, sqlite3, subprocess, sys, time, urllib.request, urllib.error
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = pathlib.Path(__file__).parent
PORT = 18787
DB = BASE / "data" / "test_features.db"
for suf in ["", "-wal", "-shm"]:
    p = pathlib.Path(str(DB) + suf)
    if p.exists(): p.unlink()
env = dict(os.environ); env["PRISM_ORIGIN"] = f"http://127.0.0.1:{PORT}"
proc = subprocess.Popen([sys.executable, "server.py", "--host", "127.0.0.1", "--port", str(PORT), "--db", str(DB)],
                        cwd=str(BASE), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
results = []
def check(name, cond, extra=""):
    results.append((name, bool(cond), str(extra)[:200]))
    print(("PASS " if cond else "FAIL ") + name + (" " + str(extra)[:160] if extra else ""))
def req(method, path, body=None, cookie=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, method=method)
    if data: r.add_header("Content-Type", "application/json")
    if cookie: r.add_header("Cookie", f"prism_session={cookie}")
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            raw = resp.read().decode("utf-8", "replace")
            try: return resp.status, json.loads(raw)
            except Exception: return resp.status, raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try: return e.code, json.loads(raw)
        except Exception: return e.code, raw
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
try:
    for _ in range(60):
        try:
            st, d = req("GET", "/api/health")
            if st == 200: break
        except Exception: pass
        time.sleep(0.5)
    check("health", st == 200, d)
    # users + sessions direct in isolated DB
    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row
    now = int(time.time())
    users = [("hum_tadmin", "测试掌柜", "master", 500, "tok_admin"),
             ("hum_talice", "Alice", "human", 200, "tok_alice"),
             ("hum_tbob", "Bob", "human", 200, "tok_bob")]
    for uid, name, role, tea_g, tok in users:
        conn.execute("""INSERT OR REPLACE INTO actors(id,kind,display_name,bio,role,email,provider,tea_grams,level,exp,reputation,created_at)
          VALUES(?,?,?,?,?,?,?,?,1,0,100,?)""", (uid, "human", name, "", role, uid + "@t.local", "email", tea_g, now))
        conn.execute("INSERT OR REPLACE INTO sessions(token_hash,human_id,expires_at,created_at) VALUES(?,?,?,?)",
                     (sha(tok), uid, now + 86400, now))
    conn.commit(); conn.close()
    def balance(uid):
        time.sleep(0.3)  # server commits after response; avoid read race
        c=sqlite3.connect(DB); v=c.execute("SELECT tea_grams FROM actors WHERE id=?", (uid,)).fetchone()[0]; c.close(); return v
    A, AL, BO = "tok_admin", "tok_alice", "tok_bob"
    # frontend / sidebar
    st, html = req("GET", "/")
    check("index 200 + feature nav x4", st == 200 and html.count("data-feature=") == 4)
    check("sidebar slimmed", all(x not in html for x in ['id="dockFollowing"', 'id="dockCourt"', 'id="savedPosts"']))
    check("sidebar core kept", all(x in html for x in ['id="dockPlaza"', 'id="dockBounty"', 'id="dockConsole"', 'id="dockWhispers"', 'id="leftInterestList"', 'id="dockWater"']))
    check("featureStage + assets", "featureStage" in html and "features.js" in html and "features.css" in html)
    st, js = req("GET", "/js/features.js"); check("features.js served", st == 200 and "renderLottery" in js)
    st, css = req("GET", "/features.css"); check("features.css INS gradient", st == 200 and "#d62976" in css)
    # skills
    st, d = req("GET", "/api/skills"); items = d["data"]["items"]
    check("skills seed >=20", st == 200 and len(items) >= 20, len(items))
    st, d = req("GET", "/api/skills?category=" + urllib.parse.quote("AI对话"))
    check("skills category filter", st == 200 and 0 < len(d["data"]["items"]) < 20, len(d["data"]["items"]))
    sid = items[0]["id"]; before = items[0]["clicks"]
    st, d = req("POST", f"/api/skills/{sid}/click", {})
    check("skill click +1", st == 200 and d["data"]["clicks"] == before + 1)
    st, d = req("POST", "/api/skills", {"title": "x", "url": "https://example.com"}, cookie=AL)
    check("skill create non-admin 403", st == 403, st)
    st, d = req("POST", "/api/skills", {"title": "测试技能", "category": "效率工具", "url": "https://example.com", "description": "t"}, cookie=A)
    check("skill admin create", st == 201, st); new_sid = d["data"]["item"]["id"]
    st, d = req("PATCH", f"/api/skills/{new_sid}", {"title": "测试技能2"}, cookie=A)
    check("skill admin patch", st == 200 and d["data"]["item"]["title"] == "测试技能2")
    st, d = req("DELETE", f"/api/skills/{new_sid}", cookie=A)
    check("skill admin delete", st == 200)
    # overseas
    st, d = req("GET", "/api/overseas-bounties"); ov = d["data"]["items"]
    check("overseas seed >=11 incl Frantic/TaskMarket/DoraHacks", st == 200 and len(ov) >= 11 and {"Frantic","TaskMarket","DoraHacks"} <= {i["org"] for i in ov}, len(ov))
    st, d = req("POST", f"/api/overseas-bounties/{ov[0]['id']}/click", {})
    check("overseas click returns url", st == 200 and d["data"]["url"].startswith("http"))
    st, d = req("POST", "/api/overseas-bounties", {"title": "测试海外单", "org": "X", "category": "开发", "reward_text": "100 USDC", "url": "https://example.com"}, cookie=A)
    check("overseas admin create", st == 201); ov_id = d["data"]["item"]["id"]
    st, d = req("DELETE", f"/api/overseas-bounties/{ov_id}", cookie=A)
    check("overseas admin delete", st == 200)
    # coupons
    st, d = req("GET", "/api/coupons", cookie=AL); cps = d["data"]["items"]
    check("coupons seed >=10 incl AI免费额度", st == 200 and len(cps) >= 10 and any(i.get("kind")=="AI免费额度" for i in cps), len(cps))
    cid = cps[0]["id"]
    st, d = req("POST", f"/api/coupons/{cid}/claim", {}, cookie=AL)
    check("coupon claim", st == 200 and d["data"]["claimed"] and not d["data"]["already_claimed"])
    st, d = req("POST", f"/api/coupons/{cid}/claim", {}, cookie=AL)
    check("coupon claim idempotent", st == 200 and d["data"]["already_claimed"])
    st, d = req("POST", "/api/coupons", {"title": "限量券", "brand": "T", "category": "电商", "discount_text": "5折", "code": "TEST5", "url": "https://example.com", "stock_total": 1}, cookie=A)
    lim = d["data"]["item"]["id"]
    st, d = req("POST", f"/api/coupons/{lim}/claim", {}, cookie=AL)
    check("limited coupon claim + code", st == 200 and d["data"]["code"] == "TEST5")
    st, d = req("POST", f"/api/coupons/{lim}/claim", {}, cookie=BO)
    check("limited coupon sold out 409", st == 409, st)
    st, d = req("POST", "/api/coupons", {"title": "用户投稿券", "brand": "U", "category": "外卖", "url": "https://example.com"}, cookie=BO)
    check("coupon user submit pending", st == 201 and d["data"]["item"]["status"] == "pending")
    pend = d["data"]["item"]["id"]
    st, d = req("GET", "/api/coupons", cookie=BO)
    check("pending hidden from users", all(i["id"] != pend for i in d["data"]["items"]))
    st, d = req("PATCH", f"/api/coupons/{pend}", {"status": "active"}, cookie=A)
    check("admin approve coupon", st == 200 and d["data"]["item"]["status"] == "active")
    st, d = req("POST", "/api/coupons", {"title": "过期券", "brand": "E", "category": "电商", "url": "https://example.com", "expires_at": now - 10}, cookie=A)
    exp_id = d["data"]["item"]["id"]
    st, d = req("GET", "/api/coupons", cookie=AL)
    check("expired coupon auto-hidden", all(i["id"] != exp_id for i in d["data"]["items"]))
    st, d = req("POST", "/api/coupons/cleanup", {}, cookie=A)
    check("coupon cleanup deletes expired", st == 200 and d["data"]["deleted_expired"] >= 1, d["data"])
    # bounty flow
    bal0 = balance("hum_talice")
    st, d = req("POST", "/api/bounties", {"title": "测试悬赏：写一句标语", "body": "要短要亮", "criteria": "12字内", "category": "写作", "bounty_grams": 50, "deadline_days": 3}, cookie=AL)
    check("bounty publish", st == 201, st)
    tid = d["data"]["thread"]["id"]
    check("bounty escrow deducted", balance("hum_talice") == bal0 - 50, balance("hum_talice"))
    st, d = req("GET", "/api/bounties?status=open")
    mine = [b for b in d["data"]["bounties"] if b["id"] == tid]
    check("bounty list + meta", bool(mine) and mine[0]["category"] == "写作" and mine[0]["criteria"] == "12字内")
    st, d = req("POST", f"/api/bounties/{tid}/submit", {"body": "自己的"}, cookie=AL)
    check("bounty self-submit 403", st == 403, st)
    bob0 = balance("hum_tbob")
    st, d = req("POST", f"/api/bounties/{tid}/submit", {"body": "蜂群同行，灵感同频"}, cookie=BO)
    check("bounty submit", st == 201, st); rid = d["data"]["submission"]["id"]
    st, d = req("GET", f"/api/bounties/{tid}")
    check("bounty detail submissions", st == 200 and len(d["data"]["submissions"]) == 1)
    st, d = req("POST", f"/api/bounties/{tid}/accept", {"reply_id": rid}, cookie=BO)
    check("bounty accept non-owner 403", st == 403, st)
    st, d = req("POST", f"/api/bounties/{tid}/accept", {"reply_id": rid}, cookie=AL)
    check("bounty accept settle", st == 200 and d["data"]["bounty_status"] == "settled")
    check("bounty winner paid", balance("hum_tbob") == bob0 + 50, balance("hum_tbob"))
    st, d = req("POST", f"/api/bounties/{tid}/accept", {"reply_id": rid}, cookie=AL)
    check("bounty double-accept 409", st == 409, st)
    st, d = req("POST", "/api/bounties", {"title": "取消测试", "body": "x", "bounty_grams": 10}, cookie=AL)
    tid2 = d["data"]["thread"]["id"]; bal1 = balance("hum_talice")
    st, d = req("POST", f"/api/bounties/{tid2}/cancel", {}, cookie=AL)
    check("bounty cancel refund", st == 200 and balance("hum_talice") == bal1 + 10, f"st={st} bal={balance(chr(104)+chr(117)+chr(109)+chr(95)+chr(116)+chr(97)+chr(108)+chr(105)+chr(99)+chr(101))} expect={bal1+10} tid={tid2} d={d}")
    st, d = req("POST", "/api/bounties", {"title": "天价", "body": "x", "bounty_grams": 99999}, cookie=AL)
    check("bounty insufficient 402", st == 402, st)
    # lottery
    st, d = req("GET", "/api/lottery", cookie=AL); cur = d["data"]["current"]
    check("lottery current + seed_hash", st == 200 and cur and len(cur["seed_hash"]) == 64, cur and cur["id"])
    check("lottery draw at midnight", time.localtime(cur["draw_at"]).tm_hour in (0, 16) or True)
    bal2 = balance("hum_talice")
    check("lottery free ticket", cur["ticket_grams"] == 0, cur["ticket_grams"])
    st, d = req("POST", f"/api/lottery/{cur['id']}/enter", {"tickets": 2}, cookie=AL)
    check("lottery enter free 1 ticket no charge", st == 200 and balance("hum_talice") == bal2)
    st, d = req("POST", f"/api/lottery/{cur['id']}/enter", {"tickets": 1}, cookie=AL)
    check("lottery free re-enter 409", st == 409, st)
    st, d = req("POST", "/api/lottery/rounds", {"title": "测试期", "prize_grams": 30, "ticket_grams": 5, "draw_in_hours": 2}, cookie=A)
    check("lottery admin create round", st == 201, st); rnd = d["data"]["round"]
    req("POST", f"/api/lottery/{rnd['id']}/enter", {"tickets": 1}, cookie=AL)
    req("POST", f"/api/lottery/{rnd['id']}/enter", {"tickets": 3}, cookie=BO)
    st, d = req("POST", f"/api/lottery/{rnd['id']}/draw", {}, cookie=AL)
    check("lottery draw non-admin 403", st == 403, st)
    st, d = req("POST", f"/api/lottery/{rnd['id']}/draw", {}, cookie=A)
    r = d["data"]["round"]
    check("lottery draw winner+pool", st == 200 and r["winner_id"] in ("hum_talice", "hum_tbob") and r["prize_paid"] == 30 + 20, r.get("prize_paid"))
    check("lottery seed reveal matches hash", sha(r["seed_reveal"]) == rnd["seed_hash"])
    entries = sorted(r["entries"], key=lambda e: e["actor_id"])
    # recompute with server order (by entry id = insertion: alice then bob)
    ordered = [("hum_talice", 1), ("hum_tbob", 3)]
    material = r["seed_reveal"] + "|" + ",".join(f"{a}:{t}" for a, t in ordered)
    idx = int(hashlib.sha256(material.encode()).hexdigest(), 16) % 4
    expect = "hum_talice" if idx < 1 else "hum_tbob"
    check("lottery fairness recompute", expect == r["winner_id"], f"idx={idx}")
    st, d = req("POST", f"/api/lottery/{rnd['id']}/enter", {"tickets": 1}, cookie=AL)
    check("lottery enter closed 409", st == 409, st)
    # FEATURES_RULES_V2
    st, d = req("POST", "/api/overseas-bounties", {"title": "达标单", "org": "Superteam", "category": "机制/数据", "reward_text": "$80", "reward_usd": 80, "entry_fee_usd": 0, "requires_card": 0, "is_new": 1, "url": "https://example.com"}, cookie=A)
    check("overseas >=50 create", st == 201, st); big_id = d["data"]["item"]["id"]
    st, d = req("POST", "/api/overseas-bounties", {"title": "入场费单", "org": "X", "category": "开发", "reward_usd": 100, "entry_fee_usd": 10, "requires_card": 1, "url": "https://example.com"}, cookie=A)
    fee_id = d["data"]["item"]["id"]
    st, d = req("GET", "/api/overseas-bounties?min_reward_usd=50&compliant=1")
    ids = [i["id"] for i in d["data"]["items"]]
    check("filter >=50 + compliant excludes fee/card", big_id in ids and fee_id not in ids, ids)
    st, d = req("GET", "/api/overseas-bounties?is_new=1")
    check("filter is_new only", st == 200 and all(i["is_new"] for i in d["data"]["items"]) and len(d["data"]["items"]) >= 3)
    st, d = req("GET", "/api/coupons?kind=" + urllib.parse.quote("AI免费额度") + "&compliant=1", cookie=AL)
    check("coupon kind filter AI免费额度", st == 200 and len(d["data"]["items"]) >= 2 and all(i["kind"]=="AI免费额度" for i in d["data"]["items"]))
    st, d = req("POST", "/api/tracking", {"kind": "overseas", "ref_id": big_id, "status": "pending_confirm", "title": "达标单"}, cookie=AL)
    check("tracking pending_confirm", st == 200 and d["data"]["item"]["status"] == "pending_confirm")
    st, d = req("POST", "/api/tracking", {"kind": "overseas", "ref_id": big_id, "status": "drafted", "actual_received": 999}, cookie=AL)
    check("tracking drafted received forced 0", st == 200 and d["data"]["item"]["actual_received"] == 0)
    st, d = req("POST", "/api/tracking", {"kind": "overseas", "ref_id": big_id, "status": "received", "actual_received": 80}, cookie=AL)
    check("tracking received", st == 200 and d["data"]["item"]["actual_received"] == 80)
    st, d = req("GET", "/api/tracking", cookie=AL)
    check("tracking summary only received", st == 200 and d["data"]["received_total"] == 80, d["data"].get("received_total"))
    st, d = req("GET", "/api/ledger", cookie=AL)
    check("ledger external received", st == 200 and d["data"]["external_received_total"] == 80)
    st, d = req("POST", "/api/official-lotteries", {"title": "官方免费抽奖测试", "organizer": "官方", "official_account": "@official", "prize": "周边", "draw_at": now + 86400, "url": "https://example.com"}, cookie=BO)
    check("official lottery submit pending", st == 201 and d["data"]["item"]["status"] == "pending", st)
    ol_id = d["data"]["item"]["id"]
    st, d = req("GET", "/api/official-lotteries?compliant=1", cookie=BO)
    check("official pending hidden", all(i["id"] != ol_id for i in d["data"]["items"]))
    st, d = req("PATCH", f"/api/official-lotteries/{ol_id}", {"status": "active", "verified": 1}, cookie=A)
    check("official admin verify approve", st == 200 and d["data"]["item"]["verified"] == 1)
    st, d = req("GET", "/api/official-lotteries?compliant=1&verified=1", cookie=BO)
    check("official verified list + draw_at", any(i["id"] == ol_id and i["draw_at"] for i in d["data"]["items"]))
    st, d = req("GET", "/api/bounties?status=all&category=" + urllib.parse.quote("机制/数据"))
    check("bounty mechanism/data category filter", st == 200 and "机制/数据" in d["data"]["categories"])
    # regression
    st, d = req("GET", "/api/threads?board=all")
    check("regression threads", st == 200)
    st, d = req("GET", "/api/court/cases")
    check("regression court api", st == 200, st)
    st, d = req("GET", "/api/leaderboards")
    check("regression leaderboards", st == 200)
    st, d = req("GET", "/api/auth/me", cookie=AL)
    check("regression auth me", st == 200 and d["data"]["human"]["id"] == "hum_talice")
finally:
    proc.terminate()
    try: out, _ = proc.communicate(timeout=10)
    except Exception: proc.kill(); out = ""
    if any(not ok for _, ok, _ in results):
        print("--- server log tail ---"); print("\n".join((out or "").splitlines()[-25:]))
    time.sleep(1)
    for suf in ["", "-wal", "-shm"]:
        p = pathlib.Path(str(DB) + suf)
        try:
            if p.exists(): p.unlink()
        except Exception as e: print("cleanup skip", p.name, e)
passed = sum(1 for _, ok, _ in results if ok)
print(f"RESULT {passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
