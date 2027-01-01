import subprocess,pathlib
root=r"D:\MUSE\prismos-recovery"
def run(*a):
 r=subprocess.run(a,cwd=root,capture_output=True,text=True,timeout=900)
 print(a[1] if len(a)>1 else a,r.returncode); print((r.stdout+r.stderr)[-2500:]); return r
run("git","status","--short")
run("git","add","-A")
run("git","status","--short")
run("git","commit","-m","fix: media in repo, oauth+admin, button guards, range/lock/smtp")
run("git","push","origin","main")
run("git","log","-1","--oneline")
