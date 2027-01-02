
# splash_fix_patch.py - fix splash stuck: CSP script-src 'self' blocks inline script.
# Move logic to external js/splash.js + CSS animation fallback auto-hide.
import os, shutil, re
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
index = os.path.join(base, "index.html")
s = open(index, encoding="utf-8").read()
if "splash.js" in s:
    print("already patched"); raise SystemExit
shutil.copyfile(index, index + ".bak-splashfix")

splash_js = """// SPLASH intro logic (external file: CSP script-src 'self' blocks inline scripts)
(function(){
  var ov=document.getElementById('splashOverlay'), v=document.getElementById('splashVideo');
  if(!ov) return;
  function done(){
    if(ov.dataset.done) return; ov.dataset.done='1';
    try{ sessionStorage.setItem('splashPlayed','1'); }catch(e){}
    ov.style.pointerEvents='none';
    ov.style.opacity='0';
    setTimeout(function(){ if(ov.parentNode) ov.parentNode.removeChild(ov); },650);
  }
  try{ if(sessionStorage.getItem('splashPlayed')){ if(ov.parentNode) ov.parentNode.removeChild(ov); return; } }catch(e){}
  if(v){
    v.addEventListener('ended',done);
    v.addEventListener('error',done);
    // if metadata loads, cap fallback to duration+1s (max 8s)
    v.addEventListener('loadedmetadata',function(){
      if(isFinite(v.duration)&&v.duration>0) setTimeout(done, Math.min(8000,(v.duration+1)*1000));
    });
    var p=v.play(); if(p&&p.catch) p.catch(done);
  }
  ov.addEventListener('click',done);
  var skip=document.getElementById('splashSkip');
  if(skip) skip.addEventListener('click',function(e){ e.stopPropagation(); done(); });
  setTimeout(done,8000); // absolute fallback: never stuck
})();
"""
os.makedirs(os.path.join(base,"js"), exist_ok=True)
open(os.path.join(base,"js","splash.js"),"w",encoding="utf-8").write(splash_js)

# CSS fallback: even if JS fails entirely, overlay auto-fades at 8.5s (style-src allows unsafe-inline)
css = """<style>
@keyframes splashAutoHide{to{opacity:0;visibility:hidden;pointer-events:none}}
#splashOverlay{animation:splashAutoHide .6s ease 8.5s forwards}
</style>
<noscript><style>#splashOverlay{display:none!important}</style></noscript>
"""
s = s.replace("<!-- SPLASH intro: MUSE蜂群互联 -->", "<!-- SPLASH intro: MUSE蜂群互联 -->\n" + css, 1)

# replace inline splash script with external file
pat = re.compile(r"<script>\s*\(function\(\)\{\s*var ov=document\.getElementById\('splashOverlay'\).*?\}\)\(\);\s*</script>", re.S)
s2, n = pat.subn('<script src="js/splash.js?v=2"></script>', s)
assert n == 1, f"inline splash script not found/replaced: {n}"
open(index,"w",encoding="utf-8").write(s2)
print("patched ok, inline replaced:", n)
