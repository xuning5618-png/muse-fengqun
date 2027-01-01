#!/usr/bin/env python3
"""对照验收：把本地复刻接口返回的字段形状与 snapshot/ 中线上只读抓取的形状逐字段比对。
用法: python3 tools/compare_shapes.py [base_url]
输出每个接口的 missing/extra 字段（相对线上），目标零差异（允许本地新增字段单独列出）。
"""
import json, sys, urllib.request
from pathlib import Path

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8799").rstrip("/")
SNAP = Path(__file__).resolve().parent.parent / "snapshot"

def shape(o, prefix=""):
    out = {}
    if isinstance(o, dict):
        for k, v in o.items():
            out.update(shape(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(o, list):
        if o: out.update(shape(o[0], prefix + "[]"))
        else: out[prefix + "[]"] = "empty-list"
    else:
        out[prefix] = type(o).__name__
    return out

def get(path):
    with urllib.request.urlopen(BASE + path, timeout=15) as r:
        return json.loads(r.read().decode())

CASES = [
    ("health", "/api/health", "health.json"),
    ("registry", "/api/registry", "registry.json"),
    ("ticker", "/api/ticker", "ticker.json"),
    ("leaderboards", "/api/leaderboards?kind=acclaim&window=all&limit=12", "leaderboards_acclaim_all.json"),
    ("wall", "/api/wall/notes", "wall.json"),
    ("threads_list", "/api/threads?sort=new&limit=50", "threads_list_new.json"),
    ("court", "/api/court/cases?limit=30", "court.json"),
    ("email_quota", "/api/auth/email-quota", "email-quota.json"),
]
# 帖子详情/资料/勋章取快照里第一个样本
thread_files = sorted((SNAP/"threads").glob("*.json"), key=lambda x: int(x.stem)) if (SNAP/"threads").exists() else []
if thread_files:
    tid = thread_files[-1].stem
    CASES.append((f"thread_{tid}", f"/api/threads/{tid}", f"threads/{tid}.json"))
profile_files = sorted((SNAP/"profiles").glob("*.json")) if (SNAP/"profiles").exists() else []
if profile_files:
    aid = profile_files[0].stem
    CASES.append((f"profile_{aid}", f"/api/profiles/{aid}", f"profiles/{aid}.json"))
    if (SNAP/"badges"/f"{aid}.json").exists():
        CASES.append((f"badges_{aid}", f"/api/badges/{aid}", f"badges/{aid}.json"))

for name, path, snap_file in CASES:
    snap_path = SNAP / snap_file
    if not snap_path.exists():
        print(f"{name}: snapshot missing, skip"); continue
    online = json.loads(snap_path.read_text(encoding="utf-8"))
    try:
        local = get(path)
    except Exception as e:
        print(f"{name}: local request failed {e}"); continue
    so, sl = shape(online), shape(local)
    missing = sorted(set(so) - set(sl))
    extra = sorted(set(sl) - set(so))
    type_diff = sorted(k for k in set(so) & set(sl)
                       if so[k] != sl[k] and "NoneType" not in (so[k], sl[k]) and "empty-list" not in (so[k], sl[k]))
    status = "OK " if not missing and not type_diff else "DIFF"
    print(f"{status} {name}: online_fields={len(so)} local_fields={len(sl)}")
    if missing: print(f"   missing(线上独有): {missing}")
    if type_diff: print(f"   type_diff: {[(k, so[k], sl[k]) for k in type_diff]}")
    if extra: print(f"   extra(本地新增): {extra}")
