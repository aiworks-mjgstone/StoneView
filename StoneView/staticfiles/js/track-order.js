/* MJG Stone: track order page */
(function(){
  var form=document.getElementById('track-form'),toast=document.getElementById('track-toast');
  form.addEventListener('submit',function(e){
    var email=document.getElementById('to-email').value.trim();
    var phone=document.getElementById('to-phone').value.trim();
    var quote=document.getElementById('to-quote').value.trim();
    if(/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)&&phone&&/^#?\s*\d+$/.test(quote))return;
    e.preventDefault();
    toast.textContent='Please enter your email, phone number and quote ID.';
    toast.classList.add('show');
  });
})();
