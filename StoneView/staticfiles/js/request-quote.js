/* MJG Stone: request a quote page */
(function(){
  // header: transparent at the top of the page, compact dark bar once scrolled
  var hdr=document.querySelector('.nav');
  var onScroll=function(){hdr.classList.toggle('scrolled',scrollY>40);};onScroll();addEventListener('scroll',onScroll,{passive:true});
  // mobile menu
  var burger=document.getElementById('burger');
  burger.addEventListener('click',function(){var o=hdr.classList.toggle('open');burger.setAttribute('aria-expanded',o);});
  var form=document.getElementById('quote-form'),toast=document.getElementById('toast');
  form.addEventListener('submit',function(e){
    var name=form.elements['name'].value.trim(),phone=form.elements['phone'].value.trim(),email=form.elements['email'].value.trim();
    if(!name||!phone||!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)){e.preventDefault();toast.textContent='Please add your name, phone number and a valid email so we can reply.';toast.classList.add('show');}
  });
})();
