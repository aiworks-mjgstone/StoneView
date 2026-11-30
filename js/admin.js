/* MJG Stone: admin demo (front-end only).
   Everything is kept in this browser's localStorage; replace load()/save() with API calls when a back end exists. */
(function(){
  if(!document.querySelector('.admin-panel'))return;

  // sign out: clear the demo session, then follow the link back to the sign-in page
  document.querySelectorAll('[data-signout]').forEach(function(a){
    a.addEventListener('click',function(){try{sessionStorage.removeItem('mjg-admin');}catch(e){}});
  });

  var uid=function(){return Date.now().toString(36)+Math.random().toString(36).slice(2,7);};
  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  var clean=function(v){return v.trim().replace(/[ \t]+/g,' ');};

  // shrink each picture before storing it so a handful of photos fits in browser storage
  function readImage(file){
    return new Promise(function(resolve,reject){
      var url=URL.createObjectURL(file),img=new Image();
      img.onload=function(){
        var max=1000,s=Math.min(1,max/Math.max(img.width,img.height));
        var c=document.createElement('canvas');c.width=Math.round(img.width*s);c.height=Math.round(img.height*s);
        c.getContext('2d').drawImage(img,0,0,c.width,c.height);
        URL.revokeObjectURL(url);
        resolve(c.toDataURL('image/jpeg',.8));
      };
      img.onerror=function(){URL.revokeObjectURL(url);reject(new Error(file.name));};
      img.src=url;
    });
  }

  /* One section per tab. Every item is a row: {id,name,location?,about?,pics:[{id,name,src}]}.
     cfg.noun  what one item is called in messages
     cfg.seed  item names to start with on the first visit
     cfg.read  turns the submitted form into an item, or returns a message string when something is missing */
  function section(key,cfg){
    var panel=document.querySelector('.admin-panel[data-section="'+key+'"]');
    if(!panel)return;
    var KEY='mjg-admin-'+key;
    var form=panel.querySelector('form'),toast=panel.querySelector('.toast'),list=panel.querySelector('.cat-list');
    var items=load();

    function load(){
      try{var saved=JSON.parse(localStorage.getItem(KEY));if(Array.isArray(saved))return saved;}catch(e){}
      return (cfg.seed||[]).map(function(n){return{id:uid(),name:n,pics:[]};});
    }
    function save(){
      try{localStorage.setItem(KEY,JSON.stringify(items));return true;}
      catch(e){say('Browser storage is full, so the newest changes will be gone after a page reload.');return false;}
    }
    var toastTimer;
    function say(msg){
      toast.textContent=msg;toast.classList.add('show');
      clearTimeout(toastTimer);toastTimer=setTimeout(function(){toast.classList.remove('show');},6000);
    }

    function addPics(item,files){
      var imgs=Array.prototype.filter.call(files,function(f){return /^image\//.test(f.type);});
      if(!imgs.length){say('Please choose picture files (JPG, PNG or WebP).');return;}
      Promise.all(imgs.map(function(f){
        return readImage(f).then(function(src){return{id:uid(),name:f.name,src:src};},function(){return null;});
      })).then(function(done){
        var ok=done.filter(Boolean);
        item.pics=item.pics.concat(ok);
        render();
        if(save())say(ok.length<imgs.length
          ?'Added '+ok.length+' of '+imgs.length+' pictures to '+item.name+'. The rest could not be read.'
          :'Added '+ok.length+(ok.length===1?' picture':' pictures')+' to '+item.name+'.');
      });
    }

    function render(){
      list.textContent='';
      if(!items.length){list.appendChild(el('p','cat-empty','Nothing here yet. Add your first '+cfg.noun+' above.'));return;}
      items.forEach(function(item){
        var row=el('section','cat-row');
        row.setAttribute('aria-label',item.name);

        var head=el('header','cat-head');
        var title=el('div','cat-title');
        title.appendChild(el('h3',null,item.name));
        if(item.location)title.appendChild(el('span','cat-count',item.location));
        title.appendChild(el('span','cat-count',item.pics.length+(item.pics.length===1?' picture':' pictures')));
        var del=el('button','cat-del','Delete '+cfg.noun);
        del.type='button';
        del.addEventListener('click',function(){
          var n=item.pics.length;
          if(!confirm('Delete "'+item.name+'"'+(n?' and its '+n+(n===1?' picture':' pictures'):'')+'?'))return;
          items=items.filter(function(c){return c!==item;});
          save();render();say('Deleted '+item.name+'.');
        });
        head.appendChild(title);head.appendChild(del);
        row.appendChild(head);
        if(item.about)row.appendChild(el('p','cat-about',item.about));

        var grid=el('div','pic-grid');
        item.pics.forEach(function(pic){
          var fig=el('figure','pic');
          var img=el('img');img.src=pic.src;img.alt=pic.name;img.loading='lazy';
          var cap=el('figcaption',null,pic.name);
          var rm=el('button','pic-del','Delete');
          rm.type='button';rm.setAttribute('aria-label','Delete '+pic.name+' from '+item.name);
          rm.addEventListener('click',function(){
            item.pics=item.pics.filter(function(p){return p!==pic;});
            save();render();
          });
          fig.appendChild(img);fig.appendChild(cap);fig.appendChild(rm);
          grid.appendChild(fig);
        });

        // last column: the upload tile (click or drop pictures on it)
        var up=el('label','pic pic-add');
        var input=el('input');input.type='file';input.accept='image/*';input.multiple=true;
        input.setAttribute('aria-label','Upload pictures to '+item.name);
        input.addEventListener('change',function(){addPics(item,input.files);});
        up.appendChild(input);
        up.appendChild(el('span','plus','+'));
        up.appendChild(el('span',null,'Upload pictures'));
        up.addEventListener('dragover',function(e){e.preventDefault();up.classList.add('over');});
        up.addEventListener('dragleave',function(){up.classList.remove('over');});
        up.addEventListener('drop',function(e){e.preventDefault();up.classList.remove('over');addPics(item,e.dataTransfer.files);});
        grid.appendChild(up);

        row.appendChild(grid);
        list.appendChild(row);
      });
    }

    form.addEventListener('submit',function(e){
      e.preventDefault();
      var item=cfg.read(form,items);
      if(typeof item==='string'){say(item);return;}
      item.id=uid();item.pics=[];
      items.unshift(item);
      save();render();form.reset();form.elements[0].focus();
      say('Added '+item.name+'. Upload its pictures in the row below.');
    });

    render();
  }

  section('materials',{
    noun:'category',
    // first visit: start with the categories already shown on the Materials page
    seed:['Marble','Granite','Limestone','Quartzite','Porcelain','Engineered Quartz'],
    read:function(form,items){
      var name=clean(form.name.value);
      if(!name){form.name.focus();return 'Please enter a category name.';}
      if(items.some(function(c){return c.name.toLowerCase()===name.toLowerCase();})){form.name.select();return '"'+name+'" already exists.';}
      return{name:name};
    }
  });

  // Kitchen and Bathroom projects share the same three fields
  var readProject=function(form){
    var title=clean(form.title.value),loc=clean(form.location.value),about=form.about.value.trim();
    if(!title){form.title.focus();return 'Please enter a title.';}
    if(!loc){form.location.focus();return 'Please enter a location.';}
    if(!about){form.about.focus();return 'Please describe the project.';}
    return{name:title,location:loc,about:about};
  };
  section('kitchen',{noun:'project',read:readProject});
  section('bathroom',{noun:'project',read:readProject});

  // tabs: click or arrow keys; the open tab is remembered for this browser tab
  var tabs=Array.prototype.slice.call(document.querySelectorAll('.admin-tab'));
  function show(tab,focus){
    tabs.forEach(function(t){
      var on=t===tab;
      t.setAttribute('aria-selected',on);t.tabIndex=on?0:-1;
      document.getElementById(t.getAttribute('aria-controls')).hidden=!on;
    });
    if(focus)tab.focus();
    try{sessionStorage.setItem('mjg-admin-tab',tab.id);}catch(e){}
  }
  tabs.forEach(function(t,i){
    t.addEventListener('click',function(){show(t);});
    t.addEventListener('keydown',function(e){
      var d=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;
      if(d){e.preventDefault();show(tabs[(i+d+tabs.length)%tabs.length],true);}
    });
  });
  var last;try{last=document.getElementById(sessionStorage.getItem('mjg-admin-tab'));}catch(e){}
  if(last&&tabs.indexOf(last)>-1)show(last);
})();
