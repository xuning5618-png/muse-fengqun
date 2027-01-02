import os, base64, hashlib, shutil, glob
base=r"D:\MUSE\prismos-recovery"
# 1. assemble video
parts=sorted(glob.glob(os.path.join(base,"splash_chunks","part*.b64")))
assert parts, "no chunks"
b64="".join(open(p).read().strip() for p in parts)
data=base64.b64decode(b64)
sha=hashlib.sha256(data).hexdigest()
print("video_bytes",len(data),"sha",sha)
assert sha=="b12302a8fc10e5123bcba389f49852db854af7a7a908dfc0366a736be1ff75f8", "sha mismatch"
dest=os.path.join(base,"frontend","assets","splash.mp4")
os.makedirs(os.path.dirname(dest),exist_ok=True)
open(dest,"wb").write(data)
print("written",dest)
# 2. patch index.html
idx=os.path.join(base,"frontend","index.html")
html=open(idx,encoding="utf-8").read()
if "splashOverlay" in html:
    print("already patched")
else:
    bak=idx+".bak-splash"
    if not os.path.exists(bak): shutil.copy2(idx,bak); print("backup",bak)
    splash='''
<!-- SPLASH intro: MUSE蜂群互联 -->
<div id="splashOverlay" style="position:fixed;inset:0;z-index:99999;background:#fff;display:flex;align-items:center;justify-content:center;transition:opacity .6s ease;cursor:pointer" title="点击跳过">
  <video id="splashVideo" src="assets/splash.mp4" muted playsinline autoplay preload="auto" style="width:100%;height:100%;object-fit:cover"></video>
  <button id="splashSkip" style="position:absolute;right:18px;bottom:18px;padding:8px 16px;border:1px solid #dbdbdb;border-radius:999px;background:rgba(255,255,255,.85);color:#111;font-size:14px;cursor:pointer">跳过</button>
</div>
<script>
(function(){
  var ov=document.getElementById('splashOverlay'),v=document.getElementById('splashVideo');
  function done(){ if(!ov||ov.dataset.done)return; ov.dataset.done=1; try{sessionStorage.setItem('splashPlayed','1')}catch(e){} ov.style.opacity='0'; setTimeout(function(){ov.remove()},650); }
  try{ if(sessionStorage.getItem('splashPlayed')){ ov.remove(); return; } }catch(e){}
  v.addEventListener('ended',done);
  v.addEventListener('error',done);
  ov.addEventListener('click',done);
  setTimeout(done,9000);
  var p=v.play(); if(p&&p.catch)p.catch(done);
})();
</script>
'''
    assert "</body>" in html
    html=html.replace("</body>", splash+"</body>",1)
    open(idx,"w",encoding="utf-8").write(html)
    print("patched index.html len",len(html))
# verify markers
h=open(idx,encoding="utf-8").read()
for m in ["splashOverlay","assets/splash.mp4","muted","playsinline","sessionStorage","跳过"]:
    print(m, m in h)
