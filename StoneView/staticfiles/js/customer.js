/* MJG Stone: customer dashboard */
(function(){
  // contact pop-up: opened from the "Contact the showroom" link
  var open=document.getElementById('contact-open'),popup=document.getElementById('contact-popup');
  if(!open||!popup)return;
  open.addEventListener('click',function(){if(popup.showModal)popup.showModal();else popup.setAttribute('open','');});
  popup.addEventListener('click',function(e){if(e.target===popup)popup.close();});
})();
// A page restored from the browser's back/forward memory is reloaded, so a
// signed-out customer is sent to the track-order page instead of seeing it again
window.addEventListener('pageshow',function(e){if(e.persisted)location.reload();});

/* "Accept the quote" pop-up.
   A four-step form (signature, details, measure date, invoice details); the
   server writes the answers onto the quote PDF and saves it as approved-<name>. */
(function(){
  var popup=document.getElementById('accept-popup');
  if(!popup)return;
  var form=document.getElementById('accept-form'),
      steps=Array.prototype.slice.call(form.querySelectorAll('[data-step]')),
      label=document.getElementById('accept-quote-label'),
      progress=document.getElementById('accept-progress'),
      toast=document.getElementById('accept-toast'),
      back=document.getElementById('accept-back'),
      next=document.getElementById('accept-next'),
      pad=document.getElementById('sig-pad'),
      sigData=document.getElementById('sig-data'),
      ctx=pad.getContext('2d'),
      current=0,signed=false,drawing=false,sending=false;

  // ---- signature pad: transparent canvas, gold ink (the server prints it dark on the PDF) ----
  function resetPad(){
    // match the canvas pixels to its size on screen so the ink is sharp
    var box=pad.getBoundingClientRect(),ratio=window.devicePixelRatio||1;
    pad.width=Math.round(box.width*ratio);pad.height=Math.round(box.height*ratio);
    ctx.scale(ratio,ratio);
    ctx.lineWidth=2.6;ctx.lineCap='round';ctx.lineJoin='round';ctx.strokeStyle='#eac383';ctx.fillStyle='#eac383';
    signed=false;
  }
  function point(e){var box=pad.getBoundingClientRect();return {x:e.clientX-box.left,y:e.clientY-box.top};}
  pad.addEventListener('pointerdown',function(e){
    e.preventDefault();
    drawing=true;signed=true;say('');
    if(pad.setPointerCapture)pad.setPointerCapture(e.pointerId);
    var p=point(e);
    // a dot, so a tap or a full stop leaves a mark
    ctx.beginPath();ctx.arc(p.x,p.y,1.3,0,Math.PI*2);ctx.fill();
    ctx.beginPath();ctx.moveTo(p.x,p.y);
  });
  pad.addEventListener('pointermove',function(e){
    if(!drawing)return;
    var p=point(e);ctx.lineTo(p.x,p.y);ctx.stroke();
  });
  ['pointerup','pointercancel','pointerleave'].forEach(function(name){
    pad.addEventListener(name,function(){drawing=false;});
  });
  document.getElementById('sig-clear').addEventListener('click',resetPad);

  // ---- measure date: typed and shown as dd/mm/yyyy, whatever the browser's own date format ----
  var measure=document.getElementById('ac-measure'),
      picker=document.getElementById('ac-measure-native'),
      pickButton=document.getElementById('ac-measure-pick');
  // 'dd/mm/yyyy' -> 'yyyy-mm-dd', or '' if it is not a real date
  function toIso(text){
    var m=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text.trim());
    if(!m)return '';
    var d=+m[1],mo=+m[2],y=+m[3],date=new Date(y,mo-1,d);
    if(date.getFullYear()!==y||date.getMonth()!==mo-1||date.getDate()!==d)return '';
    return y+'-'+('0'+mo).slice(-2)+'-'+('0'+d).slice(-2);
  }
  // put the slashes in while the customer types digits
  measure.addEventListener('input',function(e){
    var text=measure.value.replace(/[^\d\/]/g,'');
    // add the slash after a two-digit day or month, but not while deleting
    var adding=!e.inputType||e.inputType.indexOf('insert')===0;
    if(adding&&(/^\d{2}$/.test(text)||/^\d{1,2}\/\d{2}$/.test(text)))text+='/';
    // eight digits typed with no slashes, e.g. 15012027
    if(/^\d{8}$/.test(text))text=text.slice(0,2)+'/'+text.slice(2,4)+'/'+text.slice(4);
    // a slash typed right after the automatic one
    text=text.replace(/\/{2,}/g,'/');
    measure.value=text.slice(0,10);
  });
  // the Calendar button opens the browser's date picker and writes the choice back as dd/mm/yyyy
  if(typeof picker.showPicker!=='function')pickButton.hidden=true;
  pickButton.addEventListener('click',function(){
    picker.value=toIso(measure.value);
    try{picker.showPicker();}catch(err){measure.focus();}
  });
  picker.addEventListener('change',function(){
    if(!picker.value)return;
    var p=picker.value.split('-');measure.value=p[2]+'/'+p[1]+'/'+p[0];say('');
  });

  // ---- steps ----
  function say(message){toast.textContent=message;toast.classList.toggle('show',!!message);}
  function show(index){
    current=index;
    steps.forEach(function(step,i){step.hidden=i!==index;});
    back.hidden=index===0;
    next.textContent=index===steps.length-1?'Accept quote':'Next';
    progress.textContent='Step '+(index+1)+' of '+steps.length;
    say('');
    var first=steps[index].querySelector('input:not([type=hidden]):not([readonly])');
    if(first)first.focus();
  }
  function value(name){return form.elements[name].value.trim();}
  // returns what is wrong with the current step, or '' when it is complete
  function problem(){
    if(current===0)return signed?'':'Please sign in the box before continuing.';
    if(current===1){
      if(!value('name'))return 'Please enter your name.';
      if(!value('contact_mobile'))return 'Please enter a contact mobile number.';
    }
    if(current===2){
      if(!measure.value.trim())return 'Please enter a measure date.';
      var iso=toIso(measure.value);
      if(!iso)return 'Please enter the measure date as dd/mm/yyyy.';
      if(iso<measure.getAttribute('data-min'))return 'Please choose a measure date from today onwards.';
    }
    if(current===3){
      if(!value('invoice_name'))return 'Please enter the name of the person or company to invoice.';
      var email=value('invoice_email');
      if(email&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email))return 'Please enter a valid email address, or leave it empty.';
    }
    return '';
  }

  // "Next" and the Enter key both arrive here as a form submit
  form.addEventListener('submit',function(e){
    if(sending)return;
    var wrong=problem();
    if(wrong||current<steps.length-1){
      e.preventDefault();
      if(wrong)say(wrong);else show(current+1);
      return;
    }
    // last step: send the signature with the form
    sigData.value=pad.toDataURL('image/png');
    sending=true;next.disabled=true;next.textContent='Saving…';
  });
  // a warning disappears as soon as the customer starts correcting the field
  form.addEventListener('input',function(){say('');});
  back.addEventListener('click',function(){if(current>0)show(current-1);});
  document.getElementById('accept-cancel').addEventListener('click',function(){popup.close();});

  document.querySelectorAll('[data-accept]').forEach(function(button){
    button.addEventListener('click',function(){
      form.action=button.getAttribute('data-action');
      label.textContent=button.getAttribute('data-quote');
      if(popup.showModal)popup.showModal();else popup.setAttribute('open','');
      show(0);
      resetPad();
    });
  });
})();
