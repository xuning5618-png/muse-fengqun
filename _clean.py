
import os
for f in ["_push_check.py","_push_run.py","_push_go.py"]:
    p=os.path.join(r"D:\MUSE\prismos-recovery",f)
    if os.path.exists(p): os.remove(p); print("removed",f)
