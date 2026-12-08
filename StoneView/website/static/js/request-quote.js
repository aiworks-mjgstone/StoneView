/* MJG Stone: request a quote page */
(function(){
  // header: transparent at the top of the page, compact dark bar once scrolled
  var hdr=document.querySelector('.nav');
  var onScroll=function(){hdr.classList.toggle('scrolled',scrollY>40);};onScroll();addEventListener('scroll',onScroll,{passive:true});
  // mobile menu
  var burger=document.getElementById('burger');
  burger.addEventListener('click',function(){var o=hdr.classList.toggle('open');burger.setAttribute('aria-expanded',o);});
  var form=document.getElementById('quote-form'),toast=document.getElementById('toast');
  // file upload: keep to 5 files of 10 MB each
  var files=document.getElementById('f-files'),fnote=document.getElementById('f-files-note');
  var fhint=fnote.textContent;
  files.addEventListener('change',function(){
    var list=Array.prototype.slice.call(files.files),big=list.filter(function(f){return f.size>10*1024*1024;}),msg='';
    if(list.length>5)msg='Please choose 5 files or fewer.';
    else if(big.length)msg=big[0].name+' is larger than 10 MB. Please choose a smaller file.';
    if(msg){files.value='';fnote.textContent=msg;fnote.classList.add('bad');}
    else{fnote.classList.remove('bad');fnote.textContent=list.length?list.map(function(f){return f.name;}).join(', '):fhint;}
  });
  form.addEventListener('submit',function(e){
    var name=form.elements['name'].value.trim(),phone=form.elements['phone'].value.trim(),email=form.elements['email'].value.trim();
    if(!name||!phone||!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)){e.preventDefault();toast.textContent='Please add your name, phone number and a valid email so we can reply.';toast.classList.add('show');}
  });
})();
