(function () {
  'use strict';
  var state, design, lastReport, editingSite = null, busy = false;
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
    design.message=$('message').value;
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
    var order=design.apps.concat(state.apps.map(function(a){return a.id;}).filter(function(id){return design.apps.indexOf(id)<0;}));
    order.forEach(function(id){
      var a=catalog[id],i=design.apps.indexOf(id),row=node('div',undefined,'app-option'),label=node('label'),check=node('input');
      check.type='checkbox';check.checked=i>=0;check.disabled=id==='vizio';
      check.addEventListener('change',function(){updateFields();if(check.checked)design.apps.push(id);else design.apps=design.apps.filter(function(x){return x!==id;});renderApps();});
      label.appendChild(check);label.appendChild(node('span',a.label));row.appendChild(label);
      var up=btn('↑',function(){move(id,-1);},'tiny'),down=btn('↓',function(){move(id,1);},'tiny');
      up.setAttribute('aria-label','Move '+a.label+' earlier');down.setAttribute('aria-label','Move '+a.label+' later');
      up.disabled=i<=0;down.disabled=i<0||i===design.apps.length-1;
      row.appendChild(up);row.appendChild(down);list.appendChild(row);
    });
    $('appCount').textContent=design.apps.length+' / '+state.apps.length+' enabled';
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
    $('title').value=design.title;$('message').value=design.message;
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
    var valid=['title','message','theme','apps','websites'];
    var known=state.apps.map(function(a){return a.id;});
    if(!raw||typeof raw!=='object'||Array.isArray(raw)||Object.keys(raw).some(function(k){return valid.indexOf(k)<0;}))throw new Error('Only title, message, theme, apps and websites are supported.');
    if(typeof raw.title!=='string'||raw.title.trim().length<1||raw.title.length>32||typeof raw.message!=='string'||raw.message.trim().length<1||raw.message.length>180)throw new Error('Invalid title or message.');
    if(!state.themes.some(function(t){return t.id===raw.theme;}))throw new Error('Unknown theme.');
    var apps=raw.apps===undefined?known.slice():raw.apps;
    if(!Array.isArray(apps)||apps.length>known.length||apps.some(function(a){return known.indexOf(a)<0;})||new Set(apps).size!==apps.length)throw new Error('Invalid app list.');
    if(apps.indexOf('vizio')<0)apps.push('vizio');
    var websites=raw.websites===undefined?[]:raw.websites;
    if(!Array.isArray(websites)||websites.length>12)throw new Error('Invalid website list.');
    var ids=new Set();
    websites.forEach(function(w){
      if(!w||typeof w.id!=='string'||!(/^[a-z0-9][a-z0-9-]{0,31}$/).test(w.id)||ids.has(w.id)||typeof w.label!=='string'||!w.label.trim()||w.label.length>24||Object.keys(w).sort().join(',')!=='id,label,url')throw new Error('Invalid website bookmark.');
      validateWebsiteURL(w.url);ids.add(w.id);
    });
    design={title:raw.title,message:raw.message,theme:raw.theme,apps:apps,websites:websites};clearWebsiteForm();renderDesign();status('Design loaded locally. Apply when ready.');
  }
  function sendAction(action){
    if(!state||busy)return;
    busy=true;status('Sending request…');
    request('studio/action',{action:action}).then(function(r){status(r.message);}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});
  }
  function renderRemote(){
    state.apps.forEach(function(a){$('remoteApps').appendChild(btn(a.label,function(){sendAction(a.id);}));});
    Object.keys(state.inputs).forEach(function(id){$('remoteInputs').appendChild(btn(state.inputs[id],function(){sendAction(id);}));});
  }
  function diagnostics(){
    if(!state||busy)return;busy=true;$('runReport').disabled=true;status('Running read-only diagnostics…');
    request('studio/diagnostics',{}).then(function(r){
      lastReport=r.report;$('report').textContent=JSON.stringify(lastReport,null,2);
      $('reportCards').textContent='';
      var values={Mode:lastReport.mode,'API reachable':lastReport.api_reachable===null?'Not connected':lastReport.api_reachable?'Yes':'No',Power:lastReport.power};
      if(lastReport.device){values.Model=lastReport.device.model||'Unknown';values.Firmware=lastReport.device.firmware||'Unknown';values.Conjure=lastReport.device.conjure_version||'Unknown';}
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
  $('addWebsite').addEventListener('click',addWebsite);
  $('cancelWebsite').addEventListener('click',clearWebsiteForm);
  $('saveWeb').addEventListener('click',function(){apply(false);});
  $('apply').addEventListener('click',function(){apply(false);});
  $('launch').addEventListener('click',function(){apply(true);});
  $('remoteLaunch').addEventListener('click',function(){if(state&&!busy){busy=true;request('studio/relaunch',{}).then(function(r){status(r.message);}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;});}});
  $('reset').addEventListener('click',function(){if(state){design=clone(state.settings);clearWebsiteForm();renderDesign();status('Unsaved changes reset.');}});
  $('export').addEventListener('click',function(){if(state){updateFields();saveJSON('vizioforge-design.local.json',design);}});
  $('import').addEventListener('click',function(){if(state)$('file').click();});
  $('file').addEventListener('change',function(){var file=this.files[0];this.value='';if(!file)return;if(file.size>8192){status('Design file is too large.',true);return;}var reader=new FileReader();reader.onload=function(){try{loadDesign(JSON.parse(reader.result));}catch(e){status(e.message,true);}};reader.onerror=function(){status('Could not read design file.',true);};reader.readAsText(file);});
  $('runReport').addEventListener('click',diagnostics);
  $('downloadReport').addEventListener('click',function(){if(lastReport)saveJSON('vizioforge-diagnostics.local.json',lastReport);});
  request('studio/state').then(function(result){
    state=result;design=clone(result.settings);$('session').textContent=result.preview?'OFFLINE PREVIEW':result.persistent?'FORGE CORE':'LOCAL TV SESSION';
    if(result.preview)$('launch').textContent='Simulate launch ↗';
    renderDesign();renderRemote();$('apply').disabled=false;$('launch').disabled=false;$('saveWeb').disabled=false;
    status('Ready. Customize the design or open Forge Remote.');
  }).catch(function(e){status('Unable to load Studio: '+e.message,true);});
})();
