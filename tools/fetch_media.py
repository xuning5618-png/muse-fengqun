#!/usr/bin/env python3
"""只读下载快照中引用的公开媒体到 snapshot/media/（限速，跳过已存在）。
用法: python3 tools/fetch_media.py [--delay 0.35]
"""
import argparse, glob, os, re, subprocess, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "snapshot"

def collect_keys():
    keys = set()
    for f in glob.glob(str(SNAP / "**" / "*.json"), recursive=True):
        txt = Path(f).read_text(encoding="utf-8", errors="ignore")
        for m in re.findall(r"/media/([A-Za-z0-9_./-]+)", txt):
            keys.add(m.rstrip('",'))
        for m in re.findall(r'"(?:media_key|avatar_key)":\s*"([^"]+)"', txt):
            keys.add(m)
    return sorted(k for k in keys if ".." not in k)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--delay", type=float, default=0.35)
    a = ap.parse_args()
    keys = collect_keys(); ok = skip = fail = 0
    for key in keys:
        dest = SNAP / "media" / key
        if dest.is_file() and dest.stat().st_size > 0:
            skip += 1; continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["curl","-sL","--http1.1","-A","Mozilla/5.0",
                            f"https://muse.aigptastra.com/media/{key}","-o",str(dest),
                            "-w","%{http_code}"], capture_output=True, text=True)
        code = r.stdout.strip()
        if code == "200" and dest.stat().st_size > 0: ok += 1
        else:
            fail += 1; print("FAIL", code, key)
            if dest.exists(): dest.unlink()
        time.sleep(a.delay)
    total = sum(p.stat().st_size for p in (SNAP/"media").rglob("*") if p.is_file()) if (SNAP/"media").exists() else 0
    print(f"media keys={len(keys)} downloaded={ok} skipped={skip} failed={fail} total_bytes={total}")

if __name__ == "__main__":
    main()
