/* MJG Stone: track order page */
(function(){
  var form=document.getElementById('track-form'),toast=document.getElementById('track-toast');
  form.addEventListener('submit',function(e){
    var email=document.getElementById('to-email').value.trim();
    var phone=document.getElementById('to-phone').value.trim();
    if(/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)&&phone)return;
    e.preventDefault();
    toast.textContent='Please enter your email and phone number.';
    toast.classList.add('show');
  });
})();
