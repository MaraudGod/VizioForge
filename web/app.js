
(function(){
  'use strict';
  var theme=document.body.getAttribute('data-theme');
  var nodes = Array.prototype.slice.call(document.querySelectorAll('[data-action]'));
  var status = document.getElementById('status');
  var love = document.getElementById('love');
  var closeLove = document.getElementById('closeLove');
  var current=0, busy=false, loveOpen=false;
  function feedback(s, error){status.textContent=s;status.className=error?'error':'';}
  function focusAt(i){
    current=i;
    nodes.forEach(function(n,j){n.classList.toggle('focused',j===i);});
    try{nodes[i].focus({preventScroll:true});}catch(e){nodes[i].focus();}
  }
  function nearest(code){
    var a=nodes[current].getBoundingClientRect();
    var x=a.left+a.width/2,y=a.top+a.height/2,best=-1,bestScore=1e10;
    nodes.forEach(function(n,i){
      if(i===current)return;
      var b=n.getBoundingClientRect(),dx=b.left+b.width/2-x,dy=b.top+b.height/2-y;
      var primary=(code===37?-dx:code===39?dx:code===38?-dy:dy);
      var cross=(code===37||code===39)?Math.abs(dy):Math.abs(dx);
      if(primary<=2)return;
      if((code===37||code===39)&&cross>30)return;
      var score=primary+cross*3.2;
      if(score<bestScore){best=i;bestScore=score;}
    });
    if(best!==-1)focusAt(best);
  }
  function closeNote(){loveOpen=false;love.style.display='none';focusAt(current);}
  function activate(i){
    if(busy||loveOpen)return;
    var n=nodes[i],action=n.getAttribute('data-action');
    if(action==='web-library'){window.location.href=document.body.getAttribute('data-demo')==='true'?'preview-web':'web';return;}
    if(action==='return-forge'){window.location.href=document.body.getAttribute('data-demo')==='true'?'preview':'./';return;}
    if(action==='love'){loveOpen=true;love.style.display='flex';closeLove.focus();return;}
    busy=true;feedback('Requesting '+n.textContent.trim().replace(/\s+/g,' ')+' …',false);
    var xhr=new XMLHttpRequest();
    xhr.open('POST',document.body.getAttribute('data-demo')==='true'?'preview-action':'action',true);
    xhr.setRequestHeader('Content-Type','application/json');
    xhr.timeout=15000;
    xhr.onload=function(){
      busy=false;
      try{
        var r=JSON.parse(xhr.responseText);
        feedback(r.message||'No response from bridge.',!r.ok);
      }catch(e){feedback('Unexpected bridge response.',true);}
    };
    xhr.onerror=xhr.ontimeout=function(){busy=false;feedback('Bridge unavailable. Check the host terminal.',true);};
    xhr.send(JSON.stringify({action:action}));
  }
  nodes.forEach(function(n,i){
    n.addEventListener('focus',function(){current=i;nodes.forEach(function(t,j){t.classList.toggle('focused',j===i);});});
    n.addEventListener('click',function(){focusAt(i);activate(i);});
  });
  closeLove.addEventListener('click',closeNote);
  document.addEventListener('keydown',function(e){
    var code=e.keyCode;
    if(loveOpen){
      if(code===13||code===27||code===8||code===461){e.preventDefault();closeNote();}
      return;
    }
    if(code>=37&&code<=40){e.preventDefault();nearest(code);}
    else if(code===13){e.preventDefault();if(!e.repeat)activate(current);}
    else if(code===27||code===8){e.preventDefault();focusAt(0);}
  });
  focusAt(0);
  function clock(){
    var d=new Date(),h=d.getHours()%12||12,m=('0'+d.getMinutes()).slice(-2);
    document.getElementById('time').textContent=h+':'+m;
    document.getElementById('date').textContent=d.toLocaleDateString('en-US',{weekday:'long',month:'short',day:'numeric'})+' / '+(d.getHours()<12?'AM':'PM');
  }
  clock();setInterval(clock,1000);
  // Optional, purely LAN-local liveness signal for the explicitly enabled resume mode.
  if(document.body.getAttribute('data-resume')==='true'&&document.body.getAttribute('data-demo')!=='true'){
    function presence(){
      if(document.hidden===true||document.visibilityState==='hidden')return;
      try {
        var beat=new XMLHttpRequest();
        beat.open('POST','presence',true);
        beat.setRequestHeader('Content-Type','application/json');
        beat.timeout=2000;
        beat.send('{}');
      } catch(e) {}
    }
    presence();setInterval(presence,4000);
    document.addEventListener('visibilitychange',presence);
  }

  // Original data-rain effect, deliberately capped to keep older TV hardware responsive.
  var palettes={
    matrix:['#020906','rgba(2,9,6,0.16)','rgba(55,246,119,.72)','rgba(28,149,71,.45)','rgba(173,255,200,.85)'],
    amber:['#100900','rgba(16,9,0,0.16)','rgba(255,179,58,.72)','rgba(170,106,31,.45)','rgba(255,225,165,.85)'],
    ice:['#02090f','rgba(2,9,15,0.16)','rgba(82,184,255,.72)','rgba(32,115,159,.45)','rgba(185,233,255,.85)'],
    violet:['#0c0615','rgba(12,6,21,0.16)','rgba(172,104,255,.72)','rgba(106,55,164,.45)','rgba(228,194,255,.85)'],
    ember:['#130805','rgba(19,8,5,0.16)','rgba(255,99,55,.72)','rgba(175,55,29,.45)','rgba(255,182,134,.85)'],
    mono:['#080a0c','rgba(8,10,12,0.16)','rgba(201,211,222,.72)','rgba(123,133,145,.45)','rgba(245,248,255,.85)']
  };
  var palette=palettes[theme]||palettes.matrix;
  var canvas=document.getElementById('rain'),ctx=canvas.getContext('2d');
  if(!ctx)return;
  var glyphs='0123456789ABCDEF<>+=::/\\アイカキサシタチナニハヒマミヤユラリワ';
  var drops=[],cols=0,sz=15,w=0,h=0,last=0,quiet=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function resize(){
    w=canvas.width=Math.min(1280,Math.max(640,window.innerWidth));
    h=canvas.height=Math.round(w*window.innerHeight/window.innerWidth);
    sz=Math.max(12,Math.round(w/86));cols=Math.ceil(w/sz);drops=[];
    for(var i=0;i<cols;i++)drops.push({y:Math.random()*h,speed:0.7+Math.random()*1.5,delay:Math.random()});
    ctx.fillStyle=palette[0];ctx.fillRect(0,0,w,h);
  }
  function draw(ts){
    if(!quiet)requestAnimationFrame(draw);
    if(ts-last<78&&!quiet)return;last=ts;
    ctx.fillStyle=palette[1];ctx.fillRect(0,0,w,h);
    ctx.font='bold '+sz+'px monospace';
    for(var i=0;i<cols;i++){
      var d=drops[i],x=i*sz,light=x/w>.58;
      if(Math.random()<.17)continue;
      ctx.fillStyle=light?palette[2]:palette[3];
      ctx.fillText(glyphs.charAt(Math.floor(Math.random()*glyphs.length)),x,d.y);
      if(Math.random()<.09){ctx.fillStyle=palette[4];ctx.fillText(glyphs.charAt(Math.floor(Math.random()*glyphs.length)),x,d.y-sz);}
      d.y+=sz*d.speed;
      if(d.y>h&&Math.random()>.94){d.y=-Math.random()*h*.5;d.speed=.7+Math.random()*1.5;}
    }
  }
  resize();window.addEventListener('resize',resize);if(quiet){for(var k=0;k<18;k++)draw(k*100);}else{requestAnimationFrame(draw);}
})();
