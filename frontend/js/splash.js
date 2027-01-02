// SPLASH intro logic (external file: CSP script-src 'self' blocks inline scripts)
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
