/* MJG Stone: customer quotes (front-end demo only).
   QUOTES holds sample data per customer email; replace it with a call to your quoting system when a back end exists. */
(function(){
  var list=document.getElementById('quote-list'),intro=document.getElementById('quotes-intro');
  if(!list)return;

  document.querySelectorAll('[data-signout]').forEach(function(a){
    a.addEventListener('click',function(){try{sessionStorage.removeItem('mjg-customer');}catch(e){}});
  });

  // status: open = waiting on the customer, active = accepted and in progress, done = installed, expired = lapsed
  var QUOTES={
    'customer@example.com':{
      name:'Jordan',
      quotes:[
        {id:'Q-2026-0187',title:'Kitchen benchtop and island',project:'Kitchen benchtop',material:'Engineered quartz',site:'Broadbeach Waters, QLD',
         issued:'2026-11-18',validUntil:'2026-12-18',status:'open',label:'Awaiting your approval',
         next:'Reply to accept this quote and we will book your template visit.',
         items:[['Engineered quartz, 20mm, 2 slabs',4380],['Cutting, polishing and 40mm mitred island edge',2150],['Undermount sink and cooktop cut-outs',420],['Template visit and installation',1450]]},
        {id:'Q-2026-0171',title:'Kitchen splashback',project:'Splashback',material:'Porcelain',site:'Broadbeach Waters, QLD',
         issued:'2026-11-18',validUntil:'2026-12-18',status:'open',label:'Awaiting your approval',
         next:'Optional extra for the kitchen above. It can be accepted with it or left out.',
         items:[['Porcelain slab, 12mm, 1 slab',1180],['Cutting and power point cut-outs',390],['Installation',520]]},
        {id:'Q-2026-0102',title:'Ensuite double vanity',project:'Bathroom vanity',material:'Marble',site:'Broadbeach Waters, QLD',
         issued:'2026-08-04',validUntil:'2026-09-03',status:'active',label:'Accepted, in fabrication',
         next:'Template completed 21 September 2026. Installation booked for 9 December 2026.',
         items:[['Honed marble, 20mm, 1 slab',1960],['Cutting, polishing and two basin cut-outs',780],['Sealing, template visit and installation',690]]},
        {id:'Q-2025-0331',title:'Laundry benchtop',project:'Other',material:'Engineered quartz',site:'Broadbeach Waters, QLD',
         issued:'2025-10-13',validUntil:'2025-11-12',status:'done',label:'Installed',
         next:'Installed 2 December 2025.',
         items:[['Engineered quartz, 20mm, offcut',640],['Cutting, polishing and sink cut-out',410],['Installation',350]]},
        {id:'Q-2025-0274',title:'Outdoor kitchen benchtop',project:'Kitchen benchtop',material:'Granite',site:'Broadbeach Waters, QLD',
         issued:'2025-08-21',validUntil:'2025-09-20',status:'expired',label:'Expired',
         next:'This quote has lapsed. Request a new quote and we will reprice it at current slab costs.',
         items:[['Granite, 30mm, 1 slab',2240],['Cutting, polishing and barbecue cut-out',860],['Installation',640]]}
      ]
    }
  };

  var email='';try{email=sessionStorage.getItem('mjg-customer')||'';}catch(e){}
  var account=QUOTES[email]||{name:'',quotes:[]};

  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  var money=function(n){return n.toLocaleString('en-AU',{style:'currency',currency:'AUD'});};
  var day=function(iso){return new Date(iso+'T00:00:00').toLocaleDateString('en-AU',{day:'numeric',month:'long',year:'numeric'});};
  var STATUS_CLASS={open:'s-open',active:'s-active',done:'',expired:'s-expired'};

  var n=account.quotes.length,open=account.quotes.filter(function(q){return q.status==='open';}).length;
  intro.textContent=(account.name?'Welcome back, '+account.name+'. ':'')+
    (n?'You have '+n+(n===1?' quote':' quotes')+(open?', '+open+' waiting for your approval.':'.'):'');

  if(!n){list.appendChild(el('p','cat-empty','You have no quotes yet. Request a quote and it will appear here.'));return;}

  account.quotes.forEach(function(q){
    // each quote is one summary block; the total is the line items plus 10% GST
    var total=q.items.reduce(function(s,it){return s+it[1];},0)*1.1;

    var d=el('article','quote');
    var main=el('div','quote-main');
    main.appendChild(el('span','quote-id',q.id));
    main.appendChild(el('h2',null,q.title));
    main.appendChild(el('p',null,q.material+' · Issued '+day(q.issued)));
    var st=el('span','quote-status '+STATUS_CLASS[q.status],q.label);
    var tot=el('span','quote-total',money(total));
    tot.insertBefore(el('small',null,'Total inc. GST'),tot.firstChild);
    d.appendChild(main);d.appendChild(st);d.appendChild(tot);
    list.appendChild(d);
  });
})();
