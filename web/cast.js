(function(){
  'use strict';
  var $=function(id){return document.getElementById(id);},video=$('castVideo'),remote=null,selected=null,busy=false,airAvailable=false;
  function status(message,error){$('castStatus').textContent=message;$('castStatus').classList.toggle('error',!!error);}
  function call(path,body){
    var options={credentials:'same-origin',cache:'no-store'};
    if(body!==undefined){options.method='POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
    return fetch('studio/cast/'+path,options).then(function(res){return res.json().then(function(r){if(!res.ok||r.ok===false)throw new Error(r.message||'Cast request failed.');return r;});});
  }
  function httpsUrl(value){
    if(value.length>384||/[^!-~]/.test(value)||value.indexOf(String.fromCharCode(92))!==-1||!/^https:\/\//.test(value))throw new Error('Enter an HTTPS address.');
    var u=new URL(value);
    if(u.protocol!=='https:'||u.username||u.password||u.port||!(/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$/).test(u.hostname)||/\.(local|localhost|internal|home|lan|test|invalid|onion)$/.test(u.hostname))throw new Error('Use a public HTTPS domain without credentials or a custom port.');
    return value;
  }
  function buttons(){
    var paired=remote&&remote.paired,adapter=paired&&remote.google_cast,live=adapter&&['playing','paused','buffering'].indexOf(remote.state)>=0;
    $('castGoogle').disabled=!(selected&&adapter)||busy;
    $('castTVPlayer').disabled=!(selected&&selected.id&&paired)||busy;
    $('castAirPlay').disabled=!(selected&&airAvailable&&typeof video.webkitShowPlaybackTargetPicker==='function')||busy;
    $('castChoose').disabled=busy;$('castLoad').disabled=busy;$('castClear').disabled=busy||!(remote&&remote.media);
    $('castReturn').disabled=!paired||busy;
    ['castPlay','castPause','castRewind','castForward','castStop'].forEach(function(id){$(id).disabled=!live||busy;});
    $('castReceiverState').textContent=remote?remote.state:'unknown';
    $('castGoogleHint').textContent=!paired?'Pair your TV to use Google Cast or TV Player.':adapter?'Google Cast adapter installed. Loads direct media on the paired TV.':'Optional PyChromecast adapter not installed. AirPlay and TV Player remain available.';
  }
  function useSource(s){
    selected=s;video.pause();video.removeAttribute('src');airAvailable=false;
    if(s){video.src=s.id?'media/'+s.id:s.url;video.load();$('castMediaInfo').textContent=s.id?(s.size/1048576).toFixed(1)+' MiB · private file':'Direct HTTPS media';}
    else{video.load();$('castMediaInfo').textContent='No media selected';}
    buttons();
  }
  function updateState(r){
    remote=r;
    var select=$('castBookmark'),previous=select.value;select.textContent='';
    var empty=document.createElement('option');empty.value='';empty.textContent='Choose a saved website';select.appendChild(empty);
    (r.websites||[]).forEach(function(w){var o=document.createElement('option');o.value=w.id;o.textContent=w.label;o.dataset.url=w.url;select.appendChild(o);});
    if(previous)select.value=previous;
    if(!selected&&r.media)useSource(r.media);
    else if(selected&&selected.id&&(!r.media||selected.id!==r.media.id))useSource(r.media||null);
    buttons();
  }
  function refresh(){return call('state').then(updateState).catch(function(e){status(e.message,true);});}
  function action(path,body,message){
    if(busy)return;busy=true;buttons();
    call(path,body).then(function(r){status(message||r.message);return refresh();}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;buttons();});
  }
  $('castBookmark').addEventListener('change',function(){var option=this.options[this.selectedIndex];if(option&&option.dataset.url)$('castPage').value=option.dataset.url;});
  $('castWindow').addEventListener('click',function(){
    try{
      var url=httpsUrl($('castPage').value.trim());
      window.open(url,'_blank','noopener,noreferrer,popup,width=1200,height=760');
      status('Use Control Center → Screen Mirroring → Share a Window and choose the new browser window. If none opened, allow this popup.');
    }catch(e){status(e.message,true);}
  });
  $('castChoose').addEventListener('click',function(){if(!busy)$('castFile').click();});
  $('castFile').addEventListener('change',function(){
    var file=this.files[0];this.value='';if(!file||busy)return;
    var mime=/\.(mp4|m4v)$/i.test(file.name)?'video/mp4':/\.mp3$/i.test(file.name)?'audio/mpeg':'';
    if(!mime||file.size<12||file.size>1073741824){status('Choose MP4 or MP3 under 1 GiB.',true);return;}
    busy=true;buttons();status('Preparing your local file…');
    var progress=$('castProgress'),xhr=new XMLHttpRequest();progress.hidden=false;progress.value=0;
    xhr.open('POST','studio/cast/upload',true);xhr.setRequestHeader('Content-Type',mime);xhr.timeout=610000;
    xhr.upload.onprogress=function(e){if(e.lengthComputable)progress.value=Math.round(100*e.loaded/e.total);};
    function finish(){busy=false;progress.hidden=true;buttons();}
    xhr.onload=function(){try{var r=JSON.parse(xhr.responseText);if(xhr.status!==200||!r.ok)throw new Error(r.message||'File could not be prepared.');if(!remote)remote={paired:false,google_cast:false,state:'idle'};remote.media=r.media;useSource(r.media);status('Local file ready. Choose AirPlay, Google Cast or TV Player.');}catch(e){status(e.message,true);}finish();};
    xhr.onerror=xhr.ontimeout=function(){finish();status('Upload interrupted. Check Core and try again.',true);};
    xhr.send(file);
  });
  $('castClear').addEventListener('click',function(){
    if(busy)return;busy=true;buttons();
    call('clear',{}).then(function(){if(remote)remote.media=null;if(selected&&selected.id)useSource(null);status('Temporary media removed.');}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;buttons();});
  });
  $('castLoad').addEventListener('click',function(){
    try{useSource({url:httpsUrl($('castMediaUrl').value.trim()),mime:$('castMime').value});status('Direct media selected. Confirm playback in the preview.');}catch(e){status(e.message,true);}
  });
  video.addEventListener('webkitplaybacktargetavailabilitychanged',function(e){airAvailable=e.availability==='available';buttons();});
  video.addEventListener('webkitcurrentplaybacktargetiswirelesschanged',function(){status(video.webkitCurrentPlaybackTargetIsWireless?'AirPlay is connected. Select the AirPlay icon to disconnect.':'AirPlay disconnected.');});
  video.addEventListener('error',function(){if(selected)status('Preview cannot play this media. The TV may also require another format; MP4 H.264/AAC is recommended.',true);});
  $('castAirPlay').addEventListener('click',function(){
    if(selected&&typeof video.webkitShowPlaybackTargetPicker==='function'){try{video.webkitShowPlaybackTargetPicker();}catch(e){status('Use Safari’s native AirPlay controls.',true);}}
  });
  $('castGoogle').addEventListener('click',function(){if(selected)action('start',selected.id?{id:selected.id}:{url:selected.url,mime:selected.mime});});
  $('castTVPlayer').addEventListener('click',function(){if(selected&&selected.id)action('open',{id:selected.id});});
  [['castPlay','play'],['castPause','pause'],['castRewind','rewind'],['castForward','forward'],['castStop','stop']].forEach(function(pair){$(pair[0]).addEventListener('click',function(){action('control',{control:pair[1]});});});
  $('castRefresh').addEventListener('click',refresh);
  $('castReturn').addEventListener('click',function(){
    if(busy||!remote||!remote.paired)return;busy=true;buttons();
    video.pause();
    fetch('studio/relaunch',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',credentials:'same-origin'}).then(function(res){return res.json().then(function(r){if(!res.ok||!r.ok)throw new Error(r.message||'Return failed.');status('Forge requested on TV. Disconnect any active AirPlay mirroring if needed.');});}).catch(function(e){status(e.message,true);}).finally(function(){busy=false;buttons();});
  });
  document.querySelector('[data-panel="cast"]').addEventListener('click',refresh);
  setInterval(function(){if(!$('cast').hidden&&!busy&&remote&&remote.google_cast&&remote.state!=='idle')refresh();},3000);
})();
