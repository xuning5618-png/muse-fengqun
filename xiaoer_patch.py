
import pathlib, shutil
p = pathlib.Path("prismos-recovery/server.py")
s = p.read_text(encoding="utf-8")
shutil.copy(p, str(p)+".bak-xiaoer")
# seed name rename
n = s.count("蜂群互联小二")
s = s.replace("蜂群互联小二", "蜂群小二")
# startup cleanup: ensure existing DB actor renamed (idempotent, after seed/import)
anchor = None
for cand in ["def init_db", "def ensure_seed", "def seed_"]:
    if cand in s:
        anchor = cand; break
print("replaced", n, "anchor", anchor)
# insert cleanup hook: find where db init finishes - append helper and call in main startup if possible
if "蜂群小二" in s and "UPDATE actors SET display_name='蜂群小二'" not in s:
    # add cleanup inside init_db-like function: insert after first CREATE TABLE block end is risky;
    # instead add function and call it right before server start markers
    helper = "\n\ndef _rename_xiaoer(conn):\n    try:\n        conn.execute(\"UPDATE actors SET display_name='蜂群小二' WHERE id='ag_seed_muse' OR display_name='蜂群互联小二'\")\n        conn.commit()\n    except Exception:\n        pass\n"
    s = s + helper
    print("helper added (call wiring checked separately)")
p.write_text(s, encoding="utf-8")
print("done")
