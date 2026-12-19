(function(){
  'use strict';
  var $=function(id){return document.getElementById(id);};
  var demo=document.body.getAttribute('data-demo')==='true', busy=false, generation=0, active=null;
  var run=$('run'),back=$('back'),nodes=[run,back],current=0;
  function focus(i){current=i;nodes[i].focus();}
  function leave(){generation++;if(active)active.abort();window.location.replace(demo?'preview':'./');}
  function now(){return window.performance&&performance.now?performance.now():Date.now();}
  function request(method,path,data,mode,done){
    var xhr=new XMLHttpRequest(),start=now();active=xhr;var finished=false;
    function result(error){if(finished)return;finished=true;active=null;done(error,xhr,Math.max(1,now()-start));}
    try{
      xhr.open(method,path,true);xhr.timeout=12000;
      if(mode==='binary')xhr.responseType='arraybuffer';
      if(method==='POST')xhr.setRequestHeader('Content-Type',mode==='upload'?'application/octet-stream':'application/json');
      xhr.onload=function(){result(xhr.status===200?null:'Request failed');};
      xhr.onerror=xhr.ontimeout=xhr.onabort=function(){result('Connection interrupted');};
      xhr.send(data===null?null:mode==='upload'?data:JSON.stringify(data));
    }catch(e){result('Test unsupported by this browser');}
  }
  function median(values){if(!values.length)return null;values.sort(function(a,b){return a-b;});var i=Math.floor(values.length/2);return values.length%2?values[i]:(values[i-1]+values[i])/2;}
  function round(n){return n===null?null:Math.round(n*10)/10;}
  function show(id,n){$(id).textContent=n===null?'—':n.toFixed(1);}
  function start(){
    if(busy)return;if(demo){$('netStatus').textContent='Preview only. Run this test on the paired TV.';return;}
    busy=true;generation++;var ticket,token=generation,lat=[],down=[],up=[];
    $('latency').textContent=$('down').textContent=$('up').textContent='—';
    $('netStatus').textContent='Starting local test…';
    function valid(){return generation===token;}
    function stop(message){if(valid()){busy=false;$('netStatus').textContent=message;}}
    function finish(){
      var result={latency_ms:round(median(lat)),download_mbps:round(median(down)),upload_mbps:round(median(up))};
      show('latency',result.latency_ms);show('down',result.download_mbps);show('up',result.upload_mbps);
      request('POST','net/finish',{ticket:ticket,results:result},'json',function(error){
        if(!valid())return;
        stop(error?'Results shown locally; could not save to Studio.':(!lat.length||!down.length||!up.length?'Some measurements unavailable. Results saved to Studio.':'Test complete. Results available in Studio Diagnostics.'));
      });
    }
    function phase(kind,i){
      if(!valid())return;
      var max=kind==='ping'?5:kind==='download'?3:2;
      if(i>=max){if(kind==='ping')phase('download',0);else if(kind==='download')phase('upload',0);else finish();return;}
      $('netStatus').textContent=(kind==='ping'?'Measuring latency':kind==='download'?'Measuring download':'Measuring upload')+' '+(i+1)+' / '+max+'…';
      var url='net/'+kind+'?ticket='+encodeURIComponent(ticket)+'&sample='+i+'&t='+Date.now();
      if(kind==='upload'&&typeof Uint8Array==='undefined'){finish();return;}
      var data=kind==='upload'?new Uint8Array(512*1024).buffer:null;
      request(kind==='upload'?'POST':'GET',url,data,kind==='upload'?'upload':'binary',function(error,xhr,ms){
        if(!valid())return;
        if(!error){
          if(kind==='ping')lat.push(ms);
          if(kind==='download'&&xhr.response&&xhr.response.byteLength===2*1024*1024)down.push((2*1024*1024*8)/(ms*1000));
          if(kind==='upload')up.push((512*1024*8)/(ms*1000));
        }
        if(error){if(kind==='ping')phase('download',0);else if(kind==='download')phase('upload',0);else finish();return;}
        phase(kind,i+1);
      });
    }
    request('POST','net/start',{},'json',function(error,xhr){
      if(!valid())return;if(error){stop('Could not start. Wait a few seconds and try again.');return;}
      try{ticket=JSON.parse(xhr.responseText).ticket;if(!ticket)throw new Error();}catch(e){stop('Invalid response from Forge host.');return;}
      phase('ping',0);
    });
  }
  run.addEventListener('click',start);back.addEventListener('click',leave);
  nodes.forEach(function(n,i){n.addEventListener('focus',function(){current=i;});});
  document.addEventListener('keydown',function(e){var k=e.keyCode;if(k===37||k===38||k===39||k===40){e.preventDefault();focus(current===0?1:0);}else if(k===13){e.preventDefault();if(!e.repeat)(current===0?start:leave)();}else if(k===8||k===27||k===461||k===10009||e.key==='BrowserBack'||e.key==='GoBack'){e.preventDefault();leave();}});
  focus(0);
  if(document.body.getAttribute('data-resume')==='true'&&!demo){
    function beat(){if(document.hidden)return;try{var x=new XMLHttpRequest();x.open('POST','presence',true);x.setRequestHeader('Content-Type','application/json');x.timeout=2000;x.send('{}');}catch(e){}}
    beat();setInterval(beat,4000);
  }
})();
