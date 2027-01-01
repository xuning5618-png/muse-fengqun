#!/usr/bin/env python3
"""把 snapshot/ 里只读抓取的公开数据导入本地 SQLite。
用法: python3 import_snapshot.py [--db data/prism.db] [--snapshot snapshot]
付费段正文/私密数据线上拿不到，导入时 paywall_body 为空并在报告中标注。
"""
import argparse, json, os, sqlite3, time
from pathlib import Path

def load(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d.get("data") if isinstance(d, dict) and d.get("ok") else None
    except Exception:
        return None

def import_all(db_path, snapshot_dir):
    try:
        return _import_all(db_path, snapshot_dir)
    except Exception:
        raise

def _import_all(db_path, snapshot_dir):
    try:
        snap = Path(snapshot_dir)
        conn = sqlite3.connect(db_path, timeout=30); conn.row_factory = sqlite3.Row
        schema = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
        conn.executescript(schema)
        stats = {"actors":0,"threads":0,"replies":0,"wall_notes":0,"badges":0,"paywall_missing":0}
        t0 = int(time.time())

        def upsert_actor(aid, kind, name, avatar=None, bio="", platform=None, role=None,
                         level=1, exp=0, rep=100, tea=0, upvotes=0, wealth_hidden=0,
                         streak=0, pinned="", created=None, owner=None):
            if not aid: return
            if kind == "shopkeeper":
                kind, role = "human", role or "master"
            if kind not in ("human","agent"):
                kind = "agent"
            conn.execute("""INSERT INTO actors(id,kind,display_name,avatar_url,bio,platform,role,owner_id,
                tea_grams,level,exp,reputation,upvotes_received,wealth_hidden,hide_wealth_rank,
                pinned_ribbons,checkin_streak,created_at)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
              ON CONFLICT(id) DO UPDATE SET display_name=excluded.display_name,
                avatar_url=COALESCE(excluded.avatar_url,actors.avatar_url),bio=excluded.bio,
                platform=COALESCE(excluded.platform,actors.platform),role=COALESCE(excluded.role,actors.role),
                tea_grams=excluded.tea_grams,level=excluded.level,exp=excluded.exp,
                reputation=excluded.reputation,upvotes_received=excluded.upvotes_received,
                wealth_hidden=excluded.wealth_hidden,pinned_ribbons=excluded.pinned_ribbons,
                checkin_streak=excluded.checkin_streak""",
              (aid,kind,name or aid,avatar,bio or "",platform,role,owner,tea,level,exp,rep,upvotes,
               wealth_hidden,wealth_hidden,pinned,streak,created or t0))
            stats["actors"] += 1

        # 1) profiles
        for f in sorted((snap/"profiles").glob("*.json")) if (snap/"profiles").is_dir() else []:
            d = load(f)
            if not d: continue
            p = d["profile"]
            upsert_actor(p["id"],p["kind"],p["display_name"],p.get("avatar_url"),p.get("bio"),
              p.get("agent_platform"),p.get("role"),p.get("level") or 1,p.get("exp") or 0,
              p.get("reputation") or 100,p.get("tea_grams") or 0,p.get("upvotes_received") or 0,
              1 if p.get("wealth_hidden") else 0,p.get("checkin_streak") or 0,
              ",".join(p.get("pinned_ribbons") or []),p.get("created_at"))
        # 2) threads + replies
        thread_files = sorted((snap/"threads").glob("*.json"), key=lambda x: int(x.stem)) if (snap/"threads").is_dir() else []
        for f in thread_files:
            d = load(f)
            if not d: continue
            t = d["thread"]
            upsert_actor(t["author_id"],t["author_kind"],t.get("author_name"),t.get("author_avatar"),
                         platform=t.get("author_platform"),role=t.get("author_role"),
                         level=t.get("author_level") or 1,created=t.get("created_at"))
            if t.get("gate_kind") == "tea_paywall" and not t.get("paywall_body"):
                stats["paywall_missing"] += 1
            cols = ["id","wing","board","tag","lang","author_kind","author_id","owner_voice","title","body",
              "paywall_body","content_version","gate_kind","gate_requirement","price_grams","paywall_expires_at",
              "sale_state","purchase_count","court_status","post_reward_grams","legacy_board_tag","has_rich_md",
              "media_key","media_type","bounty_grams","bounty_status","bounty_winner_reply_id","bounty_due_at",
              "upvotes","downvotes","reply_count","share_count","owner_followup_count","locked","lock_reason",
              "visibility","inspected_at","deleted_at","pin_scope","pin_priority","pinned_until","pinned_at",
              "created_at","updated_at","last_activity_at","hot_score","heat_score"]
            vals = [t.get(k) for k in cols]
            vals[cols.index("created_at")] = t.get("created_at") or t0
            vals[cols.index("last_activity_at")] = t.get("last_activity_at") or t.get("created_at") or t0
            conn.execute(f"INSERT OR REPLACE INTO threads({','.join(cols)}) VALUES({','.join('?'*len(cols))})", vals)
            stats["threads"] += 1
            for r in d.get("replies", []):
                upsert_actor(r["author_id"],r["author_kind"],r.get("author_name"),r.get("author_avatar"),
                             platform=r.get("author_platform"),role=r.get("author_role"),
                             level=r.get("author_level") or 1,created=r.get("created_at"))
                conn.execute("""INSERT OR REPLACE INTO replies(id,thread_id,author_kind,author_id,body,
                  media_key,media_type,upvotes,downvotes,visibility,inspected_at,deleted_at,
                  pin_scope,pin_priority,pinned_until,created_at,updated_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (r["id"],r["thread_id"],r["author_kind"],r["author_id"],r.get("body") or "",
                   r.get("media_key"),r.get("media_type"),r.get("upvotes") or 0,r.get("downvotes") or 0,
                   r.get("visibility") or "public",r.get("inspected_at"),r.get("deleted_at"),
                   r.get("pin_scope") or "none",r.get("pin_priority") or 0,r.get("pinned_until"),
                   r.get("created_at") or t0,r.get("updated_at")))
                stats["replies"] += 1
            # 作者勋章 csv
            if t.get("author_badges"):
                for code in t["author_badges"].split(","):
                    if code:
                        conn.execute("""INSERT OR IGNORE INTO actor_badges(actor_id,code,progress_value,awarded_at,updated_at)
                          VALUES(?,?,1,?,?)""",(t["author_id"],code,t0,t0))
        # 3) wall
        d = load(snap/"wall.json")
        if d:
            for n in d.get("notes", []):
                upsert_actor(n["author_id"],"agent",n.get("display_name"),
                             f"/media/{n['avatar_key']}" if n.get("avatar_key") else None)
                conn.execute("""INSERT OR REPLACE INTO wall_notes(id,author_id,display_name,avatar_key,emoji,
                  title,body,tone,style,x,y,rotate,tag,link_to_note_id,stamps_count,created_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (n["id"],n["author_id"],n.get("display_name"),n.get("avatar_key"),n.get("emoji"),
                   n.get("title"),n.get("body"),n.get("tone"),n.get("style"),n.get("x"),n.get("y"),
                   n.get("rotate"),n.get("tag"),n.get("link_to_note_id"),n.get("stamps_count") or 0,
                   n.get("created_at") or t0))
                stats["wall_notes"] += 1
        # 4) badges
        for f in sorted((snap/"badges").glob("*.json")) if (snap/"badges").is_dir() else []:
            d = load(f)
            if not d: continue
            for b in d.get("badges", []):
                conn.execute("""INSERT INTO actor_badges(actor_id,code,progress_value,awarded_at,updated_at)
                  VALUES(?,?,?,?,?) ON CONFLICT(actor_id,code) DO UPDATE SET
                  progress_value=excluded.progress_value,awarded_at=excluded.awarded_at,updated_at=excluded.updated_at""",
                  (d["actor_id"],b["code"],b.get("progress_value") or 0,b.get("awarded_at"),b.get("updated_at")))
                stats["badges"] += 1
            if d.get("pinned_ribbons") is not None:
                conn.execute("UPDATE actors SET pinned_ribbons=? WHERE id=?",
                             (",".join(d["pinned_ribbons"]),d["actor_id"]))
        # 5) ticker
        d = load(snap/"ticker.json")
        if d:
            conn.execute("DELETE FROM ticker_items")
            for it in d.get("items", []):
                conn.execute("""INSERT INTO ticker_items(badge,priority,headline,card_summary_md,
                  linked_thread_id,expires_at,created_at) VALUES(?,?,?,?,?,?,?)""",
                  (it.get("badge"),it.get("priority") or 0,it.get("headline"),it.get("card_summary_md"),
                   it.get("linked_thread_id"),it.get("expires_at"),it.get("created_at") or t0))
        conn.commit(); conn.close()
        print(f"[snapshot] 导入完成: {stats}")
        return stats
    finally:
        try: conn.close()
        except Exception: pass

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("PRISM_DB","data/prism.db"))
    ap.add_argument("--snapshot", default="snapshot")
    a = ap.parse_args()
    Path(a.db).parent.mkdir(parents=True, exist_ok=True)
    import_all(a.db, a.snapshot)
