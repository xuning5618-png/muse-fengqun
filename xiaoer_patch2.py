
import pathlib
p=pathlib.Path("prismos-recovery/server.py")
s=p.read_text(encoding="utf-8")
# remove helper appended earlier
import re
s=re.sub(r"\n\ndef _rename_xiaoer\(conn\):.*?pass\n", "\n", s, flags=re.S)
s=s.replace("蜂群互联小二","蜂巢管家").replace("蜂群小二","蜂巢管家")
# wire cleanup into init_db after seed check
old="""        if c.execute("SELECT COUNT(*) FROM actors").fetchone()[0] == 0:
            seed(c)"""
new="""        if c.execute("SELECT COUNT(*) FROM actors").fetchone()[0] == 0:
            seed(c)
        c.execute("UPDATE actors SET display_name='蜂巢管家' WHERE id='ag_seed_muse' OR display_name IN ('蜂群互联小二','蜂群小二')")"""
assert old in s
if "蜂巢管家' WHERE" not in s:
    s=s.replace(old,new)
p.write_text(s,encoding="utf-8")
print("蜂巢管家 count",s.count("蜂巢管家"),"old left",s.count("蜂群互联小二"),s.count("蜂群小二"))
