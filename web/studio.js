(function () {
  'use strict';
  var state, design, lastReport, editingSite = null, busy = false, artTarget = null;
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
    design.motion=$('motion').checked;
    design.return_on_home=$('returnHome').checked;
    design.photo_x=Number($('photoX').value);design.photo_y=Number($('photoY').value);design.photo_zoom=Number($('photoZoom').value);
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
  function move(id, delta){
    updateFields();
    var i=design.apps.indexOf(id),j=i+delta;
    if(i<0||j<0||j>=design.apps.length)return;
    var temp=design.apps[i];design.apps[i]=design.apps[j];design.apps[j]=temp;
    renderApps();
  }
  function renderApps(){
    var list=$('appList');list.textContent='';
    var catalog={};state.apps.forEach(function(a){catalog[a.id]=a;});
    design.apps.forEach(function(id,i){
      var a=catalog[id],row=node('div',undefined,'app-option'),label=node('span',a.label,'app-name');
      if((state.artwork||[]).indexOf(id)>=0){var logo=node('img',undefined,'lineup-icon');logo.src='artwork/'+id+'?v='+Date.now();logo.alt='';row.appendChild(logo);}
      row.appendChild(label);
      var up=btn('↑',function(){move(id,-1);},'tiny'),down=btn('↓',function(){move(id,1);},'tiny');
      up.setAttribute('aria-label','Move '+a.label+' earlier');down.setAttribute('aria-label','Move '+a.label+' later');
      up.disabled=i===0;down.disabled=i===design.apps.length-1;
      row.appendChild(up);row.appendChild(down);
      var remove=btn('×',function(){if(busy)return;updateFields();design.apps=design.apps.filter(function(x){return x!==id;});renderApps();},'tiny remove-app');
      remove.setAttribute('aria-label','Remove '+a.label+' shortcut');remove.disabled=id==='vizio';remove.title=id==='vizio'?'Stock Home is always available':'Remove shortcut';
      row.appendChild(remove);list.appendChild(row);
    });
    var available=$('availableApps');available.textContent='';
    state.apps.filter(function(a){return design.apps.indexOf(a.id)<0;}).forEach(function(a){
      var row=node('div',undefined,'app-option');row.appendChild(node('span',a.label,'app-name'));
      var add=btn('+',function(){if(busy)return;updateFields();design.apps.push(a.id);renderApps();},'tiny');
      add.setAttribute('aria-label','Add '+a.label+' shortcut');row.appendChild(add);available.appendChild(row);
    });
    $('availableHeading').hidden=!available.children.length;
    $('appCount').textContent=design.apps.length+' / '+state.apps.length+' enabled';
  }
  function renderPhoto(){
    var photo=design.photo||'';
    $('photoPreview').hidden=!photo;$('removePhoto').hidden=!photo;
    if(photo)$('photoThumb').src='data:image/jpeg;base64,'+photo;else $('photoThumb').removeAttribute('src');
    $('motion').disabled=!!photo;$('cropControls').hidden=!photo;
    $('photoX').value=design.photo_x===undefined?50:design.photo_x;$('photoY').value=design.photo_y===undefined?50:design.photo_y;$('photoZoom').value=design.photo_zoom===undefined?100:design.photo_zoom;
    updateCrop();
  }
  function updateCrop(){
    var x=Number($('photoX').value),y=Number($('photoY').value),z=Number($('photoZoom').value),img=$('photoThumb');
    design.photo_x=x;design.photo_y=y;design.photo_zoom=z;
    $('xValue').textContent=x+'%';$('yValue').textContent=y+'%';$('zoomValue').textContent=z+'%';
    img.style.objectPosition=x+'% '+y+'%';img.style.transformOrigin=x+'% '+y+'%';img.style.transform='scale('+(z/100)+')';
  }
  function resetCrop(){if(!state)return;design.photo_x=50;design.photo_y=50;design.photo_zoom=100;renderPhoto();}
  function uploadPhoto(file){
    if(!state||busy||!file)return;
    if(!/^image\/(jpeg|png|webp)$/.test(file.type)||file.size>15*1024*1024){status('Choose a JPEG, PNG or WebP image under 15 MB.',true);return;}
    busy=true;$('choosePhoto').disabled=true;status('Preparing photo locally…');
    var reader=new FileReader(),img=new Image();
    function finish(message,error){busy=false;$('choosePhoto').disabled=false;status(message,error);}
    img.onload=function(){
      try{
        if(!img.width||!img.height||img.width*img.height>50*1000*1000)throw new Error('Image dimensions are too large.');
        var canvas=document.createElement('canvas'),scale=Math.min(1,1920/img.width,1920/img.height);
        canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale));
        var ctx=canvas.getContext('2d');ctx.fillStyle='#000';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,0,0,canvas.width,canvas.height);
        var data=canvas.toDataURL('image/jpeg',.83).split(',')[1],quality=.83;
        while(data.length>480000&&quality>.25){quality-=.1;data=canvas.toDataURL('image/jpeg',quality).split(',')[1];}
        if(data.length>480000)throw new Error('Photo is too complex. Try a smaller image.');
        design.photo=data;resetCrop();finish('Photo ready. Apply or launch to save.');
      }catch(e){finish(e.message,true);}
    };
    img.onerror=reader.onerror=function(){finish('Unable to read this photo.',true);};
    reader.onload=function(){img.src=reader.result;};reader.readAsDataURL(file);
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
      buttons.appendChild(btn('Remove',function(){if(busy)return;design.websites.splice(i,1);if(editingSite===site.id)clearWebsiteForm();renderWebsites();status('Bookmark removed. Save to apply.');}));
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
      clearWebsiteForm();renderWebsites();status('Bookmark ready. Save to apply.');
    }catch(e){status(e.message,true);}
  }
  function renderDesign(){
    $('title').value=design.title;$('motion').checked=design.motion!==false;$('returnHome').checked=!!design.return_on_home;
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
    var valid=['title','message','theme','apps','websites','photo','motion','return_on_home','photo_x','photo_y','photo_zoom'];
    var known=state.apps.map(function(a){return a.id;});
    if(!raw||typeof raw!=='object'||Array.isArray(raw)||Object.keys(raw).some(function(k){return valid.indexOf(k)<0;}))throw new Error('Unknown design fields.');
    if(typeof raw.title!=='string'||raw.title.trim().length<1||raw.title.length>32)throw new Error('Invalid title.');
    if(!state.themes.some(function(t){return t.id===raw.theme;}))throw new Error('Unknown theme.');
    var apps=raw.apps===undefined?known.slice():raw.apps;
    if(!Array.isArray(apps)||apps.length>known.length||apps.some(function(a){return known.indexOf(a)<0;})||new Set(apps).size!==apps.length)throw new Error('Invalid app list.');
    if(raw.message!==undefined&&apps.indexOf('web-library')<0)apps.push('web-library');
    if(apps.indexOf('vizio')<0)apps.push('vizio');
    var websites=raw.websites===undefined?[]:raw.websites;
    if(!Array.isArray(websites)||websites.length>12)throw new Error('Invalid website list.');
    var ids=new Set();
    websites.forEach(function(w){
      if(!w||typeof w.id!=='string'||!(/^[a-z0-9][a-z0-9-]{0,31}$/).test(w.id)||ids.has(w.id)||typeof w.label!=='string'||!w.label.trim()||w.label.length>24||Object.keys(w).sort().join(',')!=='id,label,url')throw new Error('Invalid website bookmark.');
      validateWebsiteURL(w.url);ids.add(w.id);
    });
    if(raw.photo!==undefined&&(typeof raw.photo!=='string'||raw.photo.length>480000||/[^A-Za-z0-9+/=]/.test(raw.photo)))throw new Error('Invalid photo.');
    if(raw.motion!==undefined&&typeof raw.motion!=='boolean')throw new Error('Invalid motion setting.');
    if(raw.return_on_home!==undefined&&typeof raw.return_on_home!=='boolean')throw new Error('Invalid return setting.');
    var x=raw.photo_x===undefined?50:raw.photo_x,y=raw.photo_y===undefined?50:raw.photo_y,z=raw.photo_zoom===undefined?100:raw.photo_zoom;
    if(!Number.isInteger(x)||!Number.isInteger(y)||!Number.isInteger(z)||x<0||x>100||y<0||y>100||z<100||z>250)throw new Error('Invalid photo framing.');
    design={title:raw.title,theme:raw.theme,apps:apps,websites:websites,photo:raw.photo||'',motion:raw.motion!==false,return_on_home:!!raw.return_on_home,photo_x:x,photo_y:y,photo_zoom:z};clearWebsiteForm();renderDesign();status('Design loaded locally. Apply when ready.');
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
  $('resetCrop').addEventListener('click',resetCrop);
  $('refreshArt').addEventListener('click',refreshArtwork);
  $('artFile').addEventListener('change',function(){var f=this.files[0];this.value='';uploadArtwork(f,artTarget);});
  $('networkOpen').addEventListener('click',openNetwork);$('networkRefresh').addEventListener('click',networkResult);
  $('choosePhoto').addEventListener('click',function(){if(state&&!busy)$('photoFile').click();});
  $('photoFile').addEventListener('change',function(){var f=this.files[0];this.value='';uploadPhoto(f);});
  $('removePhoto').addEventListener('click',function(){if(state&&!busy){design.photo='';renderPhoto();status('Photo removed. Apply to save.');}});
  $('addWebsite').addEventListener('click',addWebsite);
  $('cancelWebsite').addEventListener('click',clearWebsiteForm);
  $('saveWeb').addEventListener('click',function(){apply(false);});
  $('apply').addEventListener('click',function(){apply(false);});
  $('launch').addEventListener('click',function(){apply(true);});
  $('remoteLaunch').addEventListener('click',function(){if(state&&!busy){busy=true;request('studio/relaunch',{}).then(function(r){status(r.message);}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});}});
  $('reset').addEventListener('click',function(){if(state){design=clone(state.settings);clearWebsiteForm();renderDesign();status('Unsaved changes reset.');}});
  $('export').addEventListener('click',function(){if(state){updateFields();var exported=clone(design);delete exported.photo;exported.return_on_home=false;saveJSON('vizioforge-design.local.json',exported);status('Design exported without your private photo. Review bookmarks before sharing.');}});
  $('import').addEventListener('click',function(){if(state)$('file').click();});
  $('file').addEventListener('change',function(){var file=this.files[0];this.value='';if(!file)return;if(file.size>512000){status('Design file is too large.',true);return;}var reader=new FileReader();reader.onload=function(){try{loadDesign(JSON.parse(reader.result));}catch(e){status(e.message,true);}};reader.onerror=function(){status('Could not read design file.',true);};reader.readAsText(file);});
  $('runReport').addEventListener('click',diagnostics);
  $('downloadReport').addEventListener('click',function(){if(lastReport)saveJSON('vizioforge-diagnostics.local.json',lastReport);});
  request('studio/state').then(function(result){
    state=result;design=clone(result.settings);$('session').textContent=result.preview?'OFFLINE PREVIEW':result.persistent?'FORGE CORE':'LOCAL TV SESSION';
    if(result.preview)$('launch').textContent='Simulate launch ↗';
    renderDesign();renderRemote();renderArtwork();networkResult();$('apply').disabled=false;$('launch').disabled=false;$('saveWeb').disabled=false;
    status('Ready. Customize the design or open Forge Remote.');
  }).catch(function(e){status('Unable to load Studio: '+e.message,true);});
})();
