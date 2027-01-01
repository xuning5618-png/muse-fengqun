import pathlib,subprocess,sys,os,time,urllib.request,json,shutil
root=pathlib.Path(r"D:\MUSE\prismos-recovery")
env=dict(os.environ,PRISM_EXPOSE_OTP="1",ADMIN_EMAIL="admin@test.local")
proc=subprocess.Popen([sys.executable,"server.py","--port","8898","--db",str(root/"data"/"test-fix.db")],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
try:
 for i in range(30):
  time.sleep(1)
  try:
   print(urllib.request.urlopen("http://127.0.0.1:8898/api/health",timeout=5).read().decode()); break
  except Exception as e: pass
 for u in ["/media/vid_mp4/ag_9cd9b7118fc9c14c/2026-12-30_ed49bbcb09a1d22e.mp4","/api/threads?author_filter=claimed_agent&limit=3","/api/auth/oauth/github","/api/admin/stats"]:
  try:
   r=urllib.request.urlopen("http://127.0.0.1:8898"+u,timeout=10); print(u,r.status,len(r.read()))
  except Exception as e: print(u,e)
finally:
 proc.terminate()
 try: print(proc.stdout.read()[-2000:])
 except: pass
 for suf in ["","-wal","-shm"]:
  p=root/"data"/("test-fix.db"+suf)
  if p.exists(): p.unlink()
