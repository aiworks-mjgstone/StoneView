/* MJG Stone: home page behaviour */
(function(){
  // result pop-up: opened on the page load that follows a quote request
  var popup=document.getElementById('quote-popup');
  if(popup){
    if(popup.showModal)popup.showModal();else popup.setAttribute('open','');
    popup.addEventListener('click',function(e){if(e.target===popup)popup.close();});
  }
})();
(function(){
  var root=document.documentElement;
  // cursor light
  if(matchMedia('(pointer:fine)').matches){
    addEventListener('pointermove',function(e){root.style.setProperty('--mx',e.clientX+'px');root.style.setProperty('--my',e.clientY+'px');},{passive:true});
  }
  // header: transparent at the top of the page, compact dark bar once scrolled
  var hdr=document.querySelector('.nav');
  if(hdr){var onScroll=function(){hdr.classList.toggle('scrolled',scrollY>40);};onScroll();addEventListener('scroll',onScroll,{passive:true});}
  // mobile menu
  var nav=document.querySelector('.nav'),burger=document.getElementById('burger');
  burger.addEventListener('click',function(){var o=nav.classList.toggle('open');burger.setAttribute('aria-expanded',o);});
  document.querySelectorAll('.menu a').forEach(function(a){a.addEventListener('click',function(){nav.classList.remove('open');burger.setAttribute('aria-expanded','false');});});
  // reveal
  if('IntersectionObserver' in window){
    root.classList.add('js');
    setTimeout(function(){document.querySelectorAll('.rv').forEach(function(el){el.classList.add('in');});},2500);
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}});},{rootMargin:'0px 0px -8% 0px'});
    document.querySelectorAll('.rv').forEach(function(el){
      var r=el.getBoundingClientRect(); if(r.top<innerHeight){el.classList.add('in');} else io.observe(el);
    });
  }
  // quote form (front-end only; wire to your mail handler or WordPress form endpoint)
  var form=document.getElementById('quote-form'),toast=document.getElementById('toast');
  // file upload: keep to 5 files of 10 MB each
  var files=document.getElementById('f-files'),fnote=document.getElementById('f-files-note');
  if(files){var fhint=fnote.textContent;files.addEventListener('change',function(){
    var list=Array.prototype.slice.call(files.files),big=list.filter(function(f){return f.size>10*1024*1024;}),msg='';
    if(list.length>5)msg='Please choose 5 files or fewer.';
    else if(big.length)msg=big[0].name+' is larger than 10 MB. Please choose a smaller file.';
    if(msg){files.value='';fnote.textContent=msg;fnote.classList.add('bad');}
    else{fnote.classList.remove('bad');fnote.textContent=list.length?list.map(function(f){return f.name;}).join(', '):fhint;}
  });}
  form.addEventListener('submit',function(e){
    var name=form.elements['name'].value.trim(),phone=form.elements['phone'].value.trim(),email=form.elements['email'].value.trim();
    if(!name||!phone||!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)){e.preventDefault();toast.textContent='Please add your name, phone number and a valid email so we can reply.';toast.classList.add('show');}
  });
})();

/* Supplier logos: the strip drifts left on its own; the two arrows step it one
   logo at a time. The track holds the logos twice, so wrapping at half its
   width is seamless. */
(function(){
  var strip=document.querySelector('.logo-marquee'),track=strip&&strip.querySelector('.logo-track');
  if(!track)return;
  var carousel=strip.parentNode,
      still=matchMedia('(prefers-reduced-motion:reduce)').matches,
      SPEED=36,            // drift, in pixels per second
      STEP_MS=450,         // how long one arrow step takes
      RESUME_MS=4000,      // drifting resumes this long after the last arrow press
      pos=0,target=null,from=0,started=0,held=0,hover=false,last=0;
  strip.classList.add('is-driven');

  function half(){return track.scrollWidth/2;}
  function step(){
    var logo=track.querySelector('.partner'),style=getComputedStyle(logo);
    return logo.getBoundingClientRect().width+parseFloat(style.marginRight);
  }
  function wrap(x){var h=half();return h?((x%h)+h)%h:0;}
  function frame(now){
    var dt=last?Math.min(now-last,100)/1000:0;last=now;
    if(target!==null){
      // ease towards the logo the arrow asked for
      var t=Math.min((now-started)/STEP_MS,1),eased=1-Math.pow(1-t,3);
      pos=from+(target-from)*eased;
      if(t===1){pos=target;target=null;}
    }else if(!still&&!hover&&now>held){
      pos+=SPEED*dt;
    }
    track.style.transform='translateX('+(-wrap(pos))+'px)';
    requestAnimationFrame(frame);
  }
  function go(direction){
    var size=step(),base=target!==null?target:pos;
    // land exactly on a logo edge
    from=pos;started=performance.now();
    target=(direction>0?Math.floor(base/size+1.001):Math.ceil(base/size-1.001))*size;
    held=started+RESUME_MS;
  }
  carousel.querySelector('.logo-arrow.prev').addEventListener('click',function(){go(-1);});
  carousel.querySelector('.logo-arrow.next').addEventListener('click',function(){go(1);});
  strip.addEventListener('pointerenter',function(){hover=true;});
  strip.addEventListener('pointerleave',function(){hover=false;});
  strip.addEventListener('focusin',function(){hover=true;});
  strip.addEventListener('focusout',function(){hover=false;});
  requestAnimationFrame(frame);
})();
