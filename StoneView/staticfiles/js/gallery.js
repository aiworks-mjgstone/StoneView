/* MJG Stone: kitchen and bathroom galleries.
   A click on a project picture opens it large; the arrows (or the arrow keys, or a swipe)
   step through that project's pictures, and a click on the large picture zooms into it.
   Without this script the pictures are plain links. */
(function(){
  // long descriptions are shortened by the stylesheet; offer the rest only where something is cut off
  document.querySelectorAll('.project-more').forEach(function(btn){
    var about=document.getElementById(btn.getAttribute('aria-controls'));
    if(!about||about.scrollHeight<=about.clientHeight+4)return;
    btn.hidden=false;
    btn.addEventListener('click',function(){
      var open=about.classList.toggle('open');
      btn.setAttribute('aria-expanded',open);
      btn.textContent=open?'Read less':'Read more';
    });
  });

  var box=document.getElementById('lightbox');
  if(!box||!box.showModal)return;
  var img=document.getElementById('lightbox-img'),stage=document.getElementById('lightbox-stage'),
      caption=document.getElementById('lightbox-caption'),help=document.getElementById('lightbox-help'),
      prev=document.getElementById('lightbox-prev'),next=document.getElementById('lightbox-next'),
      zoomBtn=document.getElementById('lightbox-zoom');
  var shots=[],at=0,title='',zoomed=false;

  // zoom: the picture is enlarged around the pointer, and moving the pointer (or a finger) pans it
  function aim(e){
    var r=stage.getBoundingClientRect();
    var x=Math.min(1,Math.max(0,(e.clientX-r.left)/r.width)),y=Math.min(1,Math.max(0,(e.clientY-r.top)/r.height));
    img.style.transformOrigin=(x*100)+'% '+(y*100)+'%';
  }
  function zoom(on,e){
    zoomed=on;
    if(on&&e&&e.clientX!=null)aim(e);else if(on)img.style.transformOrigin='50% 50%';
    box.classList.toggle('zoomed',on);
    zoomBtn.setAttribute('aria-pressed',on);
    zoomBtn.setAttribute('aria-label',on?'Zoom out':'Zoom in');
    help.textContent=on?'Move to look around · select again to zoom out':'Select the picture to zoom in';
  }
  img.addEventListener('click',function(e){zoom(!zoomed,e);});
  zoomBtn.addEventListener('click',function(){zoom(!zoomed);});
  stage.addEventListener('pointermove',function(e){if(zoomed)aim(e);});

  function show(i,dir){
    at=(i+shots.length)%shots.length;
    zoom(false);
    var thumb=shots[at].querySelector('img');
    box.classList.add('loading');
    img.classList.remove('in','from-left','from-right');
    img.alt=thumb.alt;
    img.dataset.dir=dir||'';
    img.src=shots[at].href;
    caption.textContent=title+(shots.length>1?'  ·  '+(at+1)+' / '+shots.length:'');
    // have the neighbour ready so the next step is instant
    if(shots.length>1)new Image().src=shots[(at+1)%shots.length].href;
  }
  img.addEventListener('load',function(){
    box.classList.remove('loading');
    // each picture arrives from the side it was stepped to
    void img.offsetWidth;
    img.classList.add('in',img.dataset.dir==='prev'?'from-left':img.dataset.dir==='next'?'from-right':'in');
  });
  img.addEventListener('error',function(){box.classList.remove('loading');caption.textContent='This picture could not be loaded.';});

  document.querySelectorAll('[data-shots]').forEach(function(group){
    var links=Array.prototype.slice.call(group.querySelectorAll('.shot'));
    links.forEach(function(link,i){
      link.addEventListener('click',function(e){
        // leave ctrl/cmd/middle clicks alone: they open the picture in a new tab
        if(e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
        e.preventDefault();
        shots=links;title=group.dataset.title||'';
        prev.hidden=next.hidden=links.length<2;
        show(i);
        box.showModal();
      });
    });
  });

  prev.addEventListener('click',function(){show(at-1,'prev');});
  next.addEventListener('click',function(){show(at+1,'next');});
  document.getElementById('lightbox-close').addEventListener('click',function(){box.close();});
  // a click beside the picture closes the viewer
  box.addEventListener('click',function(e){if(e.target===box||e.target===stage||e.target.tagName==='FIGURE')box.close();});
  box.addEventListener('close',function(){zoom(false);img.classList.remove('in','from-left','from-right');img.removeAttribute('src');});
  box.addEventListener('keydown',function(e){
    if(e.key==='+'||e.key==='='){e.preventDefault();zoom(true);}
    if(e.key==='-'){e.preventDefault();zoom(false);}
    if(shots.length<2)return;
    if(e.key==='ArrowLeft'){e.preventDefault();show(at-1,'prev');}
    if(e.key==='ArrowRight'){e.preventDefault();show(at+1,'next');}
  });
  // swipe to step, unless the picture is zoomed (then the finger pans it)
  var startX=null;
  box.addEventListener('touchstart',function(e){startX=!zoomed&&e.touches.length===1?e.touches[0].clientX:null;},{passive:true});
  box.addEventListener('touchend',function(e){
    if(startX===null||shots.length<2)return;
    var dx=e.changedTouches[0].clientX-startX;startX=null;
    if(Math.abs(dx)>50)show(at+(dx<0?1:-1),dx<0?'next':'prev');
  });
})();
