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
