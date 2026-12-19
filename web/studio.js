(function () {
  'use strict';
  var state, design, lastReport, editingSite = null, busy = false, artTarget = null, selectedPhoto = 0;
  var $=function(id){return document.getElementById(id);};
  function status(message, error){
    $('status').textContent=message;
    $('status').classList.toggle('error',!!error);
  }
  function request(path, body){
    var options={credentials:'same-origin',cache:'no-store'};
    if(body!==undefined){options.method='POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
    return fetch(path,options).then(function(res){
      return res.json().then(function(result){if(!res.ok||result.ok===false)throw new Error(result.message||'Bridge request failed.');return result;});
    });
  }
  function clone(data){return JSON.parse(JSON.stringify(data));}
  function node(tag,text,cls){
    var n=document.createElement(tag);
    if(text!==undefined)n.textContent=text;
    if(cls)n.className=cls;
    return n;
  }
  function btn(text,fn,cls){var b=node('button',text,cls);b.type='button';b.addEventListener('click',fn);return b;}
  function updateFields(){
    design.title=$('title').value;
    design.brand=$('brand').value;design.subtitle=$('subtitle').value;
    design.motion=$('motion').checked;
    design.return_on_home=$('returnHome').checked;
    design.photo_motion=$('photoMotion').checked;
    design.photo_interval=Number($('photoInterval').value);
    design.app_size=Number($('appSize').value);design.quick_size=Number($('quickSize').value);
    updateCrop();
  }
  function updateSizeLabels(){
    $('appSizeValue').textContent=(10-Number($('appSize').value))+' per row';
    $('quickSizeValue').textContent=(8-Number($('quickSize').value))+' per row';
    $('intervalValue').textContent=$('photoInterval').value+' seconds';
  }
  function renderThemes(){
    $('themes').textContent='';
    state.themes.forEach(function(t){
      var b=btn('',function(){updateFields();design.theme=t.id;renderThemes();},'theme');
      b.setAttribute('aria-pressed',String(design.theme===t.id));
      var swatch=node('span',undefined,'swatch');
      swatch.style.setProperty('--swatch-color',t.accent);swatch.style.setProperty('--swatch-bg',t.background);swatch.style.color=t.accent;
      var copy=node('span');copy.appendChild(node('strong',t.name));copy.appendChild(node('small',t.description));
      b.appendChild(swatch);b.appendChild(copy);$('themes').appendChild(b);
    });
  }
  function shortcutCatalog(){
    return state.apps.concat(state.tools||[]).concat((design.websites||[]).map(function(w){return {id:'web:'+w.id,label:w.label,mark:'↗'};}));
  }
  function move(key,id,delta){
    if(busy)return;
    updateFields();
    var list=design[key],i=list.indexOf(id),j=i+delta;
    if(i<0||j<0||j>=list.length)return;
    var temp=list[i];list[i]=list[j];list[j]=temp;renderApps();
  }
  function renderShortcuts(key,listId,availableId,headingId,countId,limit){
    var list=$(listId),available=$(availableId),catalog=shortcutCatalog(),lookup={};
    list.textContent='';available.textContent='';
    catalog.forEach(function(a){lookup[a.id]=a;});
    function toggle(a,enabled){
      if(busy)return;
      updateFields();
      if(enabled&&design[key].length>=limit){status('This section supports up to '+limit+' tiles.',true);renderApps();return;}
      if(enabled&&design[key].indexOf(a.id)<0)design[key].push(a.id);
      else if(!enabled)design[key]=design[key].filter(function(x){return x!==a.id;});
      renderApps();
    }
    function rowFor(a,enabled,i){
      var row=node('div',undefined,'app-option'),check=node('input',undefined,'tile-toggle');
      check.type='checkbox';check.checked=enabled;check.setAttribute('aria-label','Show '+a.label+' in '+(key==='apps'?'app lineup':'quick access'));
      check.addEventListener('change',function(){toggle(a,check.checked);});row.appendChild(check);
      if((state.artwork||[]).indexOf(a.id)>=0){var logo=node('img',undefined,'lineup-icon');logo.src='artwork/'+a.id+'?v='+Date.now();logo.alt='';row.appendChild(logo);}
      row.appendChild(node('span',a.label,'app-name'));
      if(enabled){
        var up=btn('↑',function(){move(key,a.id,-1);},'tiny'),down=btn('↓',function(){move(key,a.id,1);},'tiny');
        up.setAttribute('aria-label','Move '+a.label+' earlier');down.setAttribute('aria-label','Move '+a.label+' later');
        up.disabled=i===0;down.disabled=i===design[key].length-1;
        row.appendChild(up);row.appendChild(down);
        var remove=btn('×',function(){toggle(a,false);},'tiny remove-app');remove.setAttribute('aria-label','Hide '+a.label);row.appendChild(remove);
      }else{
        var add=btn('+',function(){toggle(a,true);},'tiny');add.setAttribute('aria-label','Add '+a.label);row.appendChild(add);
      }
      return row;
    }
    design[key].forEach(function(id,i){if(lookup[id])list.appendChild(rowFor(lookup[id],true,i));});
    catalog.filter(function(a){return design[key].indexOf(a.id)<0;}).forEach(function(a){available.appendChild(rowFor(a,false,0));});
    $(headingId).hidden=!available.children.length;$(countId).textContent=design[key].length+' / '+limit+' enabled';
  }
  function renderApps(){
    renderShortcuts('apps','appList','availableApps','availableHeading','appCount',24);
    renderShortcuts('quick','quickList','availableQuick','availableQuickHeading','quickCount',16);
  }
  function photoItems(){
    return (design.photo?[{image:design.photo,x:design.photo_x,y:design.photo_y,zoom:design.photo_zoom}]:[]).concat(design.photos||[]);
  }
  function storePhotos(items){
    var first=items[0]||{image:'',x:50,y:50,zoom:100};
    design.photo=first.image;design.photo_x=first.x;design.photo_y=first.y;design.photo_zoom=first.zoom;design.photos=items.slice(1);
  }
  function renderPhoto(){
    var items=photoItems();selectedPhoto=Math.max(0,Math.min(selectedPhoto,items.length-1));
    var photo=items[selectedPhoto],strip=$('photoStrip');
    strip.textContent='';
    items.forEach(function(p,i){
      var b=btn('',function(){if(busy)return;updateCrop();selectedPhoto=i;renderPhoto();},'photo-select'),img=node('img');
      img.src='data:image/jpeg;base64,'+p.image;img.alt='';b.appendChild(img);b.setAttribute('aria-label','Select photo '+(i+1));b.setAttribute('aria-pressed',String(i===selectedPhoto));strip.appendChild(b);
    });
    $('photoPreview').hidden=!photo;$('removePhoto').hidden=!photo;$('photoOptions').hidden=!photo;
    $('choosePhoto').disabled=busy||items.length>=6;
    if(photo)$('photoThumb').src='data:image/jpeg;base64,'+photo.image;else $('photoThumb').removeAttribute('src');
    $('motion').disabled=!!photo;$('cropControls').hidden=!photo;
    $('photoX').value=photo?photo.x:50;$('photoY').value=photo?photo.y:50;$('photoZoom').value=photo?photo.zoom:100;
    updateCrop();
  }
  function updateCrop(){
    var x=Number($('photoX').value),y=Number($('photoY').value),z=Number($('photoZoom').value),img=$('photoThumb'),items=photoItems();
    if(items[selectedPhoto]){items[selectedPhoto].x=x;items[selectedPhoto].y=y;items[selectedPhoto].zoom=z;storePhotos(items);}
    $('xValue').textContent=x+'%';$('yValue').textContent=y+'%';$('zoomValue').textContent=z+'%';
    img.style.objectPosition=x+'% '+y+'%';img.style.transformOrigin=x+'% '+y+'%';img.style.transform='scale('+(z/100)+')';
  }
  function resetCrop(){if(!state||busy)return;$('photoX').value=50;$('photoY').value=50;$('photoZoom').value=100;updateCrop();}
  function preparePhoto(file){
    return new Promise(function(resolve,reject){
      if(!/^image\/(jpeg|png|webp)$/.test(file.type)||file.size>15*1024*1024){reject(new Error('Choose JPEG, PNG or WebP under 15 MB.'));return;}
      var reader=new FileReader(),img=new Image();
      img.onload=function(){
        try{
          if(!img.width||!img.height||img.width*img.height>50000000)throw new Error('Image dimensions are too large.');
          var canvas=document.createElement('canvas'),scale=Math.min(1,1920/img.width,1920/img.height);
          canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale));
          var ctx=canvas.getContext('2d');ctx.fillStyle='#000';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,0,0,canvas.width,canvas.height);
          var data=canvas.toDataURL('image/jpeg',.83).split(',')[1],quality=.83;
          while(data.length>480000&&quality>.25){quality-=.1;data=canvas.toDataURL('image/jpeg',quality).split(',')[1];}
          if(data.length>480000)throw new Error('Photo is too complex. Try a smaller image.');
          resolve({image:data,x:50,y:50,zoom:100});
        }catch(e){reject(e);}
      };
      img.onerror=reader.onerror=function(){reject(new Error('Unable to read photo.'));};
      reader.onload=function(){img.src=reader.result;};reader.readAsDataURL(file);
    });
  }
  function uploadPhotos(files){
    if(!state||busy||!files.length)return;
    updateCrop();
    var items=photoItems(),room=6-items.length;
    if(files.length>room){status('Select at most '+room+' more photos (six total).',true);return;}
    busy=true;$('choosePhoto').disabled=true;status('Preparing photos privately…');
    var queue=Promise.resolve(),added=[];
    files.forEach(function(file){queue=queue.then(function(){return preparePhoto(file);}).then(function(photo){added.push(photo);});});
    queue.then(function(){storePhotos(items.concat(added));selectedPhoto=items.length;status('Photos ready. Apply or launch to save.');})
      .catch(function(e){status(e.message+' No new photos were added.',true);})
      .finally(function(){busy=false;renderPhoto();});
  }
  function clearWebsiteForm(){
    editingSite=null;$('siteTitle').value='';$('siteUrl').value='';
    $('addWebsite').textContent='Add bookmark';$('cancelWebsite').hidden=true;
  }
  function validateWebsiteURL(url){
    if(typeof url!=='string'||!url||url.length>384||/[^!-~]/.test(url)||url.indexOf(String.fromCharCode(92))>=0)throw new Error('Use a valid HTTPS URL (up to 384 characters).');
    var parsed=new URL(url);
    if(parsed.protocol!=='https:'||parsed.username||parsed.password||parsed.port||!/^https:\/\//.test(url))throw new Error('Only HTTPS websites without credentials or custom ports are supported.');
    var host=parsed.hostname;
    if(!/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$/.test(host)||/\.(local|localhost|internal|home|lan|test|invalid|onion)$/.test(host))throw new Error('Use a public domain name, not a local or numeric address.');
    return url;
  }
  function renderWebsites(){
    var list=$('siteList');list.textContent='';
    design.websites=design.websites||[];
    $('websiteCount').textContent=design.websites.length+' / 12';
    if(!design.websites.length)list.appendChild(node('p','No bookmarks yet.','compact'));
    design.websites.forEach(function(site,i){
      var row=node('div',undefined,'site-row'),copy=node('div',undefined,'site-copy'),buttons=node('div',undefined,'actions');
      copy.appendChild(node('strong',site.label));copy.appendChild(node('small',site.url));row.appendChild(copy);
      var up=btn('↑',function(){moveWebsite(i,-1);},'tiny'),down=btn('↓',function(){moveWebsite(i,1);},'tiny');
      up.disabled=i===0;down.disabled=i===design.websites.length-1;
      up.setAttribute('aria-label','Move '+site.label+' earlier');down.setAttribute('aria-label','Move '+site.label+' later');
      buttons.appendChild(up);buttons.appendChild(down);
      buttons.appendChild(btn('Edit',function(){editingSite=site.id;$('siteTitle').value=site.label;$('siteUrl').value=site.url;$('addWebsite').textContent='Update bookmark';$('cancelWebsite').hidden=false;$('siteTitle').focus();}));
      buttons.appendChild(btn('Remove',function(){if(busy)return;design.websites.splice(i,1);["apps","quick"].forEach(function(k){design[k]=design[k].filter(function(id){return id!=="web:"+site.id;});});renderApps();if(editingSite===site.id)clearWebsiteForm();renderWebsites();status('Bookmark removed. Save to apply.');}));
      row.appendChild(buttons);list.appendChild(row);
    });
  }
  function moveWebsite(i,delta){
    if(busy)return;
    var j=i+delta;if(j<0||j>=design.websites.length)return;
    var tmp=design.websites[i];design.websites[i]=design.websites[j];design.websites[j]=tmp;renderWebsites();
  }
  function addWebsite(){
    if(!state||busy)return;
    try{
      var label=$('siteTitle').value.trim(),url=validateWebsiteURL($('siteUrl').value.trim());
      if(!label||label.length>24)throw new Error('Enter a website name of 1–24 characters.');
      if(!editingSite&&design.websites.length>=12)throw new Error('The web library supports up to 12 bookmarks.');
      var site={id:editingSite||'site-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,8),label:label,url:url};
      if(editingSite)design.websites=design.websites.map(function(w){return w.id===editingSite?site:w;});
      else design.websites.push(site);
      clearWebsiteForm();renderWebsites();renderApps();status('Bookmark ready. Save to apply.');
    }catch(e){status(e.message,true);}
  }
  function renderDesign(){
    $('title').value=design.title;$('brand').value=design.brand||'';$('subtitle').value=design.subtitle===undefined?'CUSTOM HOME':design.subtitle;
    $('photoMotion').checked=!!design.photo_motion;$('photoInterval').value=design.photo_interval||20;
    $('appSize').value=design.app_size||3;$('quickSize').value=design.quick_size||4;updateSizeLabels();
    $('motion').checked=design.motion!==false;$('returnHome').checked=!!design.return_on_home;
    $('returnHome').disabled=!state.persistent;renderPhoto();
    renderThemes();renderApps();renderWebsites();
  }
  function refreshPreview(){ $('preview').src='preview?v='+Date.now(); }
  function apply(launch){
    if(!state||busy)return;
    updateFields();busy=true;$('apply').disabled=true;$('launch').disabled=true;$('saveWeb').disabled=true;
    request('studio/config',design).then(function(r){
      state.settings=clone(r.settings);design=clone(r.settings);clearWebsiteForm();renderDesign();refreshPreview();
      if(launch)return request('studio/relaunch',{}).then(function(r){status(r.message);});
      status((state.persistent?'Design saved to your private Core profile.':'Design applied to this session.')+' Use Launch on TV to reload the physical screen.');
    }).catch(function(e){status(e.message,true);}).finally(function(){busy=false;$('apply').disabled=false;$('launch').disabled=false;$('saveWeb').disabled=false;});
  }
  function saveJSON(filename,data){
    var blob=new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json'});
    var url=URL.createObjectURL(blob),a=node('a');
    a.href=url;a.download=filename;document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(url);},500);
  }
  function loadDesign(raw){
    var valid=['title','message','theme','apps','websites','photo','photos','motion','return_on_home','photo_x','photo_y','photo_zoom','photo_motion','photo_interval','quick','app_size','quick_size','brand','subtitle'];
    if(!raw||typeof raw!=='object'||Array.isArray(raw)||Object.keys(raw).some(function(k){return valid.indexOf(k)<0;}))throw new Error('Unknown design fields.');
    if(typeof raw.title!=='string'||!raw.title.trim()||raw.title.length>32)throw new Error('Invalid title.');
    if(!state.themes.some(function(t){return t.id===raw.theme;}))throw new Error('Unknown theme.');
    var websites=raw.websites===undefined?[]:raw.websites;
    if(!Array.isArray(websites)||websites.length>12)throw new Error('Invalid website list.');
    var ids=new Set();
    websites.forEach(function(w){
      if(!w||typeof w.id!=='string'||!(/^[a-z0-9][a-z0-9-]{0,31}$/).test(w.id)||ids.has(w.id)||typeof w.label!=='string'||!w.label.trim()||w.label.length>24||Object.keys(w).sort().join(',')!=='id,label,url')throw new Error('Invalid website bookmark.');
      validateWebsiteURL(w.url);ids.add(w.id);
    });
    var known=state.apps.concat(state.tools||[]).map(function(a){return a.id;}).concat(websites.map(function(w){return 'web:'+w.id;}));
    function list(value,defaults,limit){
      var v=value===undefined?defaults.slice():value;
      if(!Array.isArray(v)||v.length>limit||v.some(function(a){return known.indexOf(a)<0;})||new Set(v).size!==v.length)throw new Error('Invalid shortcut list.');
      return v.slice();
    }
    function integer(value,fallback,low,high){
      var v=value===undefined?fallback:value;
      if(!Number.isInteger(v)||v<low||v>high)throw new Error('Invalid numeric setting.');
      return v;
    }
    function flag(value,fallback){if(value!==undefined&&typeof value!=='boolean')throw new Error('Invalid option.');return value===undefined?fallback:value;}
    function label(value,fallback,max){if(value===undefined)return fallback;if(typeof value!=='string'||value.length>max||/[\x00-\x1f]/.test(value))throw new Error('Invalid header text.');return value;}
    function photo(p){
      if(typeof p.image!=='string'||!p.image||p.image.length>480000||/[^A-Za-z0-9+/=]/.test(p.image))throw new Error('Invalid photo.');
      return {image:p.image,x:integer(p.x,50,0,100),y:integer(p.y,50,0,100),zoom:integer(p.zoom,100,100,250)};
    }
    var apps=list(raw.apps,state.apps.map(function(a){return a.id;}),24);
    if(raw.message!==undefined){['web-library','vizio'].forEach(function(id){if(apps.indexOf(id)<0)apps.push(id);});}
    var gallery=[];
    if(raw.photo)gallery.push(photo({image:raw.photo,x:raw.photo_x,y:raw.photo_y,zoom:raw.photo_zoom}));
    else if(raw.photo!==undefined&&raw.photo!=='')throw new Error('Invalid photo.');
    if(raw.photos!==undefined){
      if(!Array.isArray(raw.photos)||raw.photos.length>5||(raw.photos.length&&!gallery.length))throw new Error('Invalid photo gallery.');
      raw.photos.forEach(function(p){gallery.push(photo(p));});
    }
    design={title:raw.title,theme:raw.theme,apps:apps,quick:list(raw.quick,['hdmi1','hdmi2','hdmi3','network-test'],16),websites:websites,
      motion:flag(raw.motion,true),return_on_home:flag(raw.return_on_home,false),photo_motion:flag(raw.photo_motion,false),
      photo_interval:integer(raw.photo_interval,20,5,120),app_size:integer(raw.app_size,3,1,7),quick_size:integer(raw.quick_size,4,1,7),
      brand:label(raw.brand,'',60),subtitle:label(raw.subtitle,'CUSTOM HOME',48)};
    storePhotos(gallery);selectedPhoto=0;clearWebsiteForm();renderDesign();status('Design loaded locally. Apply when ready.');
  }
  function sendAction(action){
    if(!state||busy)return;
    busy=true;status('Sending request…');
    request('studio/action',{action:action}).then(function(r){status(r.message);}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});
  }
  function renderRemote(){
    state.apps.filter(function(a){return a.id!=='web-library';}).forEach(function(a){$('remoteApps').appendChild(btn(a.label,function(){sendAction(a.id);}));});
    Object.keys(state.inputs).forEach(function(id){$('remoteInputs').appendChild(btn(state.inputs[id],function(){sendAction(id);}));});
  }
  function renderArtwork(){
    $('artList').textContent='';
    state.apps.filter(function(a){return a.id!=='web-library';}).forEach(function(a){
      var row=node('div',undefined,'art-option'),picture=node('div',undefined,'art-picture'),has=(state.artwork||[]).indexOf(a.id)>=0;
      if(has){var img=node('img');img.src='artwork/'+a.id+'?v='+Date.now();img.alt=a.label;picture.appendChild(img);}else picture.textContent=a.label;
      row.appendChild(picture);row.appendChild(node('strong',a.label));
      var actions=node('div',undefined,'actions');
      actions.appendChild(btn('Upload',function(){if(!busy){artTarget=a.id;$('artFile').click();}}));
      var clear=btn('Remove',function(){saveArtwork(a.id,'');});clear.disabled=!has;actions.appendChild(clear);
      row.appendChild(actions);$('artList').appendChild(row);
    });
  }
  function applyArtwork(r){state.artwork=r.artwork;renderArtwork();renderApps();refreshPreview();}
  function saveArtwork(slug,image){
    if(!state||busy)return;busy=true;
    request('studio/artwork',{slug:slug,image:image}).then(function(r){applyArtwork(r);status('Artwork saved. Launch on TV to refresh the lineup.');}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});
  }
  function uploadArtwork(file,slug){
    if(!state||busy||!file||!slug)return;
    if(!/^image\/(jpeg|png|webp)$/.test(file.type)||file.size>10*1024*1024){status('Choose an image under 10 MB.',true);return;}
    busy=true;var reader=new FileReader(),img=new Image();
    img.onload=function(){
      try{
        if(!img.width||!img.height||img.width*img.height>50000000)throw new Error('Image dimensions too large.');
        var canvas=document.createElement('canvas'),scale=Math.min(1,512/img.width,512/img.height);
        canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale));canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);
        var data=canvas.toDataURL('image/png').split(',')[1];
        if(data.length>428000){var ctx=canvas.getContext('2d');ctx.globalCompositeOperation='destination-over';ctx.fillStyle='#111';ctx.fillRect(0,0,canvas.width,canvas.height);data=canvas.toDataURL('image/jpeg',.8).split(',')[1];}
        busy=false;saveArtwork(slug,data);
      }catch(e){busy=false;status(e.message,true);}
    };
    reader.onerror=img.onerror=function(){busy=false;status('Unable to load image.',true);};
    reader.onload=function(){img.src=reader.result;};reader.readAsDataURL(file);
  }
  function refreshArtwork(){
    if(!state||busy)return;busy=true;$('refreshArt').disabled=true;status('Fetching VIZIO catalog and available artwork…');
    request('studio/artwork-refresh',{}).then(function(r){applyArtwork(r);status(r.count?'Loaded '+r.count+' app images. Launch on TV to refresh.':'No supported icons returned. You can upload local artwork instead.',!r.count);}).catch(function(){status('VIZIO artwork unavailable over supported HTTPS. Upload local artwork instead.',true);}).finally(function(){busy=false;$('refreshArt').disabled=false;});
  }
  function networkResult(){
    if(!state)return;
    request('studio/network').then(function(r){
      var list=$('networkCards');list.textContent='';
      if(!r.result){$('networkResult').textContent='No TV network test yet.';return;}
      var values={'Download (LAN)':r.result.download_mbps,'Upload (LAN)':r.result.upload_mbps,'HTTP latency':r.result.latency_ms};
      Object.keys(values).forEach(function(k,i){var card=node('div',undefined,'report-item');card.appendChild(node('small',k));card.appendChild(node('strong',values[k]===null?'Unavailable':values[k].toFixed(1)+(i===2?' ms':' Mbps')));list.appendChild(card);});
      $('networkResult').textContent='Last TV test: '+new Date(r.result.recorded_at*1000).toLocaleString();
    }).catch(function(e){status(e.message,true);});
  }
  function openNetwork(){
    if(!state||busy||state.preview){status('A paired TV is required for a real network test.',true);return;}
    busy=true;request('studio/network-open',{}).then(function(r){status(r.message);}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});
  }
  function diagnostics(){
    if(!state||busy)return;busy=true;$('runReport').disabled=true;status('Running read-only diagnostics…');
    request('studio/diagnostics',{}).then(function(r){
      lastReport=r.report;$('report').textContent=JSON.stringify(lastReport,null,2);
      $('reportCards').textContent='';
      var values={Mode:lastReport.mode,'API reachable':lastReport.api_reachable===null?'Not connected':lastReport.api_reachable?'Yes':'No',Power:lastReport.power};
      if(lastReport.device){values.Model=lastReport.device.model||'Unknown';values.Firmware=lastReport.device.firmware||'Unknown';values.Conjure=lastReport.device.conjure_version||'Unknown';values.AirPlay=lastReport.device.airplay_version||'Not reported';values.Ethernet=lastReport.device.ethernet_capable===true?'Reported capable':lastReport.device.ethernet_capable===false?'Not reported capable':'Unknown';}
      Object.keys(values).forEach(function(k){var item=node('div',undefined,'report-item');item.appendChild(node('small',k));item.appendChild(node('strong',String(values[k])));$('reportCards').appendChild(item);});
      $('downloadReport').disabled=false;status('Diagnostics complete. Review the filtered report before sharing.');
    }).catch(function(e){status(e.message,true);}).finally(function(){busy=false;$('runReport').disabled=false;});
  }
  Array.prototype.forEach.call(document.querySelectorAll('[data-panel]'),function(b){
    b.addEventListener('click',function(){
      Array.prototype.forEach.call(document.querySelectorAll('[data-panel]'),function(x){x.classList.toggle('active',x===b);x.setAttribute('aria-pressed',String(x===b));});
      Array.prototype.forEach.call(document.querySelectorAll('.panel'),function(p){p.hidden=p.id!==b.getAttribute('data-panel');});
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-key]'),function(b){b.addEventListener('click',function(){sendAction('key:'+b.getAttribute('data-key'));});});
  ['photoX','photoY','photoZoom'].forEach(function(id){$(id).addEventListener('input',function(){if(state)updateCrop();});});
  var drag=null, cropPreview=$('photoPreview');
  cropPreview.addEventListener('pointerdown',function(e){if(!state||busy||!design.photo)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,px:Number($('photoX').value),py:Number($('photoY').value)};try{cropPreview.setPointerCapture(e.pointerId);}catch(err){}e.preventDefault();});
  cropPreview.addEventListener('pointermove',function(e){if(!drag||e.pointerId!==drag.id)return;var r=cropPreview.getBoundingClientRect();$('photoX').value=Math.round(Math.max(0,Math.min(100,drag.px-(e.clientX-drag.x)*100/r.width)));$('photoY').value=Math.round(Math.max(0,Math.min(100,drag.py-(e.clientY-drag.y)*100/r.height)));updateCrop();});
  ['pointerup','pointercancel','lostpointercapture'].forEach(function(event){cropPreview.addEventListener(event,function(){drag=null;});});
  ['appSize','quickSize','photoInterval'].forEach(function(id){$(id).addEventListener('input',updateSizeLabels);});
  $('resetCrop').addEventListener('click',resetCrop);
  $('refreshArt').addEventListener('click',refreshArtwork);
  $('artFile').addEventListener('change',function(){var f=this.files[0];this.value='';uploadArtwork(f,artTarget);});
  $('networkOpen').addEventListener('click',openNetwork);$('networkRefresh').addEventListener('click',networkResult);
  $('choosePhoto').addEventListener('click',function(){if(state&&!busy)$('photoFile').click();});
  $('photoFile').addEventListener('change',function(){var files=Array.prototype.slice.call(this.files);this.value='';uploadPhotos(files);});
  $('removePhoto').addEventListener('click',function(){if(state&&!busy){var items=photoItems();items.splice(selectedPhoto,1);storePhotos(items);renderPhoto();status('Photo removed. Apply to save.');}});
  $('addWebsite').addEventListener('click',addWebsite);
  $('cancelWebsite').addEventListener('click',clearWebsiteForm);
  $('saveWeb').addEventListener('click',function(){apply(false);});
  $('apply').addEventListener('click',function(){apply(false);});
  $('launch').addEventListener('click',function(){apply(true);});
  $('remoteLaunch').addEventListener('click',function(){if(state&&!busy){busy=true;request('studio/relaunch',{}).then(function(r){status(r.message);}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});}});
  $('reset').addEventListener('click',function(){if(state){design=clone(state.settings);clearWebsiteForm();renderDesign();status('Unsaved changes reset.');}});
  $('export').addEventListener('click',function(){if(state){updateFields();var exported=clone(design);delete exported.photo;delete exported.photos;exported.return_on_home=false;saveJSON('vizioforge-design.local.json',exported);status('Design exported without your private photos. Review bookmarks before sharing.');}});
  $('import').addEventListener('click',function(){if(state)$('file').click();});
  $('file').addEventListener('change',function(){var file=this.files[0];this.value='';if(!file)return;if(file.size>3100000){status('Design file is too large.',true);return;}var reader=new FileReader();reader.onload=function(){try{loadDesign(JSON.parse(reader.result));}catch(e){status(e.message,true);}};reader.onerror=function(){status('Could not read design file.',true);};reader.readAsText(file);});
  $('runReport').addEventListener('click',diagnostics);
  $('downloadReport').addEventListener('click',function(){if(lastReport)saveJSON('vizioforge-diagnostics.local.json',lastReport);});
  request('studio/state').then(function(result){
    state=result;design=clone(result.settings);$('session').textContent=result.preview?'OFFLINE PREVIEW':result.persistent?'FORGE CORE':'LOCAL TV SESSION';
    if(result.preview)$('launch').textContent='Simulate launch ↗';
    renderDesign();renderRemote();renderArtwork();networkResult();$('apply').disabled=false;$('launch').disabled=false;$('saveWeb').disabled=false;
    status('Ready. Customize the design or open Forge Remote.');
  }).catch(function(e){status('Unable to load Studio: '+e.message,true);});
})();
