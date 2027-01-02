#!/usr/bin/env python3
"""Make the splash intro play on every visit (idempotent).

Removes the sessionStorage once-per-session gate from frontend/js/splash.js
while preserving ended/error handling, click/skip, metadata cap, and the
8-second absolute fallback. Also bumps the splash.js cache version in
frontend/index.html so browsers fetch the new logic after deployment.
"""
from pathlib import Path
import hashlib
import re
import shutil

ROOT = Path(__file__).resolve().parent
SPLASH = ROOT / "frontend" / "js" / "splash.js"
INDEX = ROOT / "frontend" / "index.html"


def backup(path: Path) -> None:
    bak = path.with_name(path.name + ".bak-everyvisit")
    if not bak.exists():
        shutil.copy2(path, bak)
        print(f"backup: {bak.relative_to(ROOT)}")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def main() -> None:
    splash = SPLASH.read_text(encoding="utf-8")
    original_splash = splash
    splash = splash.replace(
        "// SPLASH intro logic (external file: CSP script-src 'self' blocks inline scripts)",
        "// SPLASH intro logic: play on every visit (external file: CSP script-src 'self' blocks inline scripts)",
    )
    splash = splash.replace(
        "    try{ sessionStorage.setItem('splashPlayed','1'); }catch(e){}\n",
        "",
    )
    splash = splash.replace(
        "  try{ if(sessionStorage.getItem('splashPlayed')){ if(ov.parentNode) ov.parentNode.removeChild(ov); return; } }catch(e){}\n",
        "",
    )

    required = [
        "v.addEventListener('ended',done)",
        "v.addEventListener('error',done)",
        "ov.addEventListener('click',done)",
        "skip.addEventListener('click'",
        "setTimeout(done,8000)",
        "ov.style.opacity='0'",
        "ov.style.pointerEvents='none'",
    ]
    missing = [item for item in required if item not in splash]
    if missing:
        raise SystemExit(f"missing required splash behavior: {missing}")
    if "sessionStorage" in splash or "splashPlayed" in splash:
        raise SystemExit("sessionStorage splash gate still present")

    if splash != original_splash:
        backup(SPLASH)
        SPLASH.write_text(splash, encoding="utf-8", newline="\n")
        print(f"updated: frontend/js/splash.js sha256={sha(splash)}")
    else:
        print(f"unchanged: frontend/js/splash.js sha256={sha(splash)}")

    index = INDEX.read_text(encoding="utf-8")
    original_index = index
    index, count = re.subn(
        r"(js/splash\.js\?v=)[^\"']+",
        r"\g<1>3-everyvisit",
        index,
        count=1,
    )
    if count == 0:
        index, count = re.subn(
            r"(js/splash\.js)(?=[\"'])",
            r"\g<1>?v=3-everyvisit",
            index,
            count=1,
        )
    if count != 1 or "js/splash.js?v=3-everyvisit" not in index:
        raise SystemExit("could not bump splash.js cache version in index.html")
    if index != original_index:
        backup(INDEX)
        INDEX.write_text(index, encoding="utf-8", newline="\n")
        print("updated: frontend/index.html splash.js?v=3-everyvisit")
    else:
        print("unchanged: frontend/index.html splash.js?v=3-everyvisit")

    print("PASS splash plays every visit; skip/ended/error/timeout fallback retained")


if __name__ == "__main__":
    main()
