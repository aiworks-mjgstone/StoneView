/* MJG Stone: Manage gallery page.
   Kitchen and Bathroom projects are saved in MongoDB through the manage-gallery endpoints;
   their pictures are chosen from the Instagram folder in SharePoint. */
(function(){
  var root=document.querySelector('.manage');
  if(!root||!document.querySelector('.manage-panel'))return;

  // Back: return to the page the visitor came from; the link itself leads home when there is none
  document.querySelectorAll('[data-back]').forEach(function(a){
    a.addEventListener('click',function(e){
      var here=location.origin+'/';
      if(history.length>1&&document.referrer.indexOf(here)===0){e.preventDefault();history.back();}
    });
  });

  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  var clean=function(v){return v.trim().replace(/\s+/g,' ');};
  var plural=function(n,word){return n+' '+word+(n===1?'':'s');};
  var thumb=function(name){return root.dataset.thumbnailUrl+'?name='+encodeURIComponent(name);};

  // every request answers with JSON; a failed one carries {error} written for staff
  function api(url,options){
    return fetch(url,Object.assign({credentials:'same-origin',headers:{'Accept':'application/json'}},options)).then(function(res){
      return res.json().catch(function(){return{};}).then(function(body){
        if(!res.ok)throw new Error(body.error||'Something went wrong. Please try again.');
        return body;
      });
    },function(){throw new Error('The server could not be reached. Please check your connection and try again.');});
  }

  /* ---- picture picker: one dialog shared by both tabs ---- */
  var picker=(function(){
    var dlg=document.getElementById('picker'),grid=document.getElementById('picker-grid'),status=document.getElementById('picker-status'),
        count=document.getElementById('picker-count'),search=document.getElementById('picker-search'),sort=document.getElementById('picker-sort'),more=document.getElementById('picker-more');
    var PAGE=60;               // tiles added at a time, so hundreds of previews are not requested at once
    var all=null,loading=null; // the SharePoint pictures, fetched on first use; they arrive newest first
    var shown=[],drawn=0,chosen=[],onDone=null;

    function load(){
      if(all)return Promise.resolve(all);
      if(!loading)loading=api(root.dataset.mediaUrl).then(function(body){all=body.pictures||[];return all;},function(err){loading=null;throw err;});
      return loading;
    }
    function say(msg){status.textContent=msg;status.hidden=!msg;}
    function tally(){count.textContent=chosen.length?plural(chosen.length,'picture')+' selected':'Select the pictures for this project.';}

    function tile(pic){
      var b=el('button','pic pic-choice');
      b.type='button';
      b.setAttribute('aria-pressed',chosen.indexOf(pic.file_name)>-1);
      b.setAttribute('aria-label',pic.file_name);
      var img=el('img');img.src=thumb(pic.file_name);img.alt='';img.loading='lazy';img.decoding='async';
      b.appendChild(img);
      b.appendChild(el('span','pic-name',pic.file_name));
      b.appendChild(el('span','pic-tick','✓'));
      b.addEventListener('click',function(){
        var i=chosen.indexOf(pic.file_name);
        if(i>-1)chosen.splice(i,1);else chosen.push(pic.file_name);
        b.setAttribute('aria-pressed',i===-1);
        tally();
      });
      return b;
    }
    function draw(){
      shown.slice(drawn,drawn+PAGE).forEach(function(pic){grid.appendChild(tile(pic));});
      drawn=Math.min(drawn+PAGE,shown.length);
      more.hidden=drawn>=shown.length;
      if(!more.hidden)more.textContent='Show more pictures ('+(shown.length-drawn)+' left)';
    }
    function filter(){
      var q=search.value.trim().toLowerCase();
      shown=q?all.filter(function(p){return p.file_name.toLowerCase().indexOf(q)>-1;}):all.slice();
      // file names start with the date of the post, so the order of the names is the order of the dates
      if(sort.value==='oldest')shown.reverse();
      else if(sort.value==='selected'){
        // the pictures ticked right now come first; each group keeps latest first
        var ticked=shown.filter(function(p){return chosen.indexOf(p.file_name)>-1;});
        shown=ticked.concat(shown.filter(function(p){return chosen.indexOf(p.file_name)===-1;}));
      }
      grid.textContent='';drawn=0;
      say(shown.length?'':(all.length?'No pictures match "'+search.value.trim()+'".':'There are no pictures in the SharePoint folder yet.'));
      draw();
    }

    search.addEventListener('input',filter);
    sort.addEventListener('change',function(){filter();document.getElementById('picker-body').scrollTop=0;});
    more.addEventListener('click',draw);
    document.getElementById('picker-cancel').addEventListener('click',function(){dlg.close();});
    document.getElementById('picker-done').addEventListener('click',function(){
      var byName={};(all||[]).forEach(function(p){byName[p.file_name]=p;});
      if(onDone)onDone(chosen.filter(function(n){return byName[n];}));
      dlg.close();
    });
    // a click on the backdrop closes the dialog without changing the selection
    dlg.addEventListener('click',function(e){if(e.target===dlg)dlg.close();});

    return{
      // selected: file names already chosen; done(names) is called when the selection is confirmed
      open:function(selected,done){
        chosen=selected.slice();onDone=done;
        search.value='';sort.value='latest';grid.textContent='';more.hidden=true;tally();
        say('Loading pictures from SharePoint…');
        if(dlg.showModal)dlg.showModal();else dlg.setAttribute('open','');
        load().then(filter,function(err){say(err.message);});
      }
    };
  })();

  /* ---- one section per tab: the form, and the list of saved projects under it ---- */
  function section(panel){
    var url=panel.dataset.projectsUrl;
    var form=panel.querySelector('form'),toast=panel.querySelector('.toast'),list=panel.querySelector('.cat-list');
    var picked=form.querySelector('[data-picked]'),pick=form.querySelector('[data-pick]'),submit=form.querySelector('[type=submit]');
    var csrf=form.querySelector('[name=csrfmiddlewaretoken]').value;
    var projects=[],selected=[]; // selected: file names of the pictures chosen for the project being added

    var toastTimer;
    function say(msg){
      toast.textContent=msg;toast.classList.add('show');
      clearTimeout(toastTimer);toastTimer=setTimeout(function(){toast.classList.remove('show');},6000);
    }

    // the chosen pictures sit before the "Choose from SharePoint" tile, each with a Remove button
    function renderPicked(){
      Array.prototype.slice.call(picked.querySelectorAll('figure')).forEach(function(f){f.remove();});
      selected.forEach(function(name){
        var fig=el('figure','pic');
        var img=el('img');img.src=thumb(name);img.alt=name;img.loading='lazy';
        var rm=el('button','pic-del','Remove');
        rm.type='button';rm.setAttribute('aria-label','Remove '+name);
        rm.addEventListener('click',function(){
          selected=selected.filter(function(n){return n!==name;});
          renderPicked();pick.focus();
        });
        fig.appendChild(img);fig.appendChild(el('figcaption',null,name));fig.appendChild(rm);
        picked.insertBefore(fig,pick);
      });
      pick.lastElementChild.textContent=selected.length?'Change pictures':'Choose from SharePoint';
    }
    pick.addEventListener('click',function(){
      picker.open(selected,function(names){selected=names;renderPicked();});
    });

    function render(){
      list.textContent='';
      if(!projects.length){list.appendChild(el('p','cat-empty','Nothing here yet. Add your first project above.'));return;}
      projects.forEach(function(project){
        var row=el('section','cat-row');
        row.setAttribute('aria-label',project.title);

        var head=el('header','cat-head');
        var title=el('div','cat-title');
        title.appendChild(el('h3',null,project.title));
        if(project.location)title.appendChild(el('span','cat-count',project.location));
        title.appendChild(el('span','cat-count',plural(project.pictures.length,'picture')));
        var del=el('button','cat-del','Delete project');
        del.type='button';
        del.addEventListener('click',function(){
          if(!confirm('Delete "'+project.title+'"? Its pictures stay in SharePoint.'))return;
          del.disabled=true;
          api(url+encodeURIComponent(project.id)+'/',{method:'DELETE',headers:{'Accept':'application/json','X-CSRFToken':csrf}}).then(function(){
            projects=projects.filter(function(p){return p!==project;});
            render();say('Deleted '+project.title+'.');
          },function(err){del.disabled=false;say(err.message);});
        });
        head.appendChild(title);head.appendChild(del);
        row.appendChild(head);
        if(project.about)row.appendChild(el('p','cat-about',project.about));

        if(project.pictures.length){
          var grid=el('div','pic-grid');
          project.pictures.forEach(function(pic){
            var fig=el('figure','pic');
            var img=el('img');img.src=thumb(pic.file_name);img.alt=pic.file_name;img.loading='lazy';
            fig.appendChild(img);fig.appendChild(el('figcaption',null,pic.file_name));
            grid.appendChild(fig);
          });
          row.appendChild(grid);
        }
        list.appendChild(row);
      });
    }

    form.addEventListener('submit',function(e){
      e.preventDefault();
      var data={title:clean(form.title.value),location:clean(form.location.value),about:form.about.value.trim(),pictures:selected};
      if(!data.title){form.title.focus();say('Please enter a title.');return;}
      if(!data.location){form.location.focus();say('Please enter a location.');return;}
      if(!data.about){form.about.focus();say('Please describe the project.');return;}
      submit.disabled=true;
      api(url,{method:'POST',headers:{'Accept':'application/json','Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(data)}).then(function(body){
        projects.unshift(body.project);
        selected=[];renderPicked();render();form.reset();form.title.focus();
        say('Saved '+body.project.title+'.');
      },function(err){say(err.message);}).then(function(){submit.disabled=false;});
    });

    list.appendChild(el('p','cat-empty','Loading projects…'));
    api(url).then(function(body){projects=body.projects||[];render();},function(err){
      list.textContent='';list.appendChild(el('p','cat-empty',err.message));
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll('.manage-panel[data-projects-url]'),section);

  // tabs: click or arrow keys; the open tab is remembered for this browser tab
  var tabs=Array.prototype.slice.call(document.querySelectorAll('.manage-tab'));
  function show(tab,focus){
    tabs.forEach(function(t){
      var on=t===tab;
      t.setAttribute('aria-selected',on);t.tabIndex=on?0:-1;
      document.getElementById(t.getAttribute('aria-controls')).hidden=!on;
    });
    if(focus)tab.focus();
    try{sessionStorage.setItem('mjg-gallery-tab',tab.id);}catch(e){}
  }
  tabs.forEach(function(t,i){
    t.addEventListener('click',function(){show(t);});
    t.addEventListener('keydown',function(e){
      var d=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;
      if(d){e.preventDefault();show(tabs[(i+d+tabs.length)%tabs.length],true);}
    });
  });
  var last;try{last=document.getElementById(sessionStorage.getItem('mjg-gallery-tab'));}catch(e){}
  if(last&&tabs.indexOf(last)>-1)show(last);
})();
