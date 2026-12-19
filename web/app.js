
(function(){
  'use strict';
  var theme=document.body.getAttribute('data-theme');
  var nodes = Array.prototype.slice.call(document.querySelectorAll('[data-action]'));
  var status = document.getElementById('status');
  var current=0, busy=false;
  var demo=document.body.getAttribute('data-demo')==='true', web=document.body.getAttribute('data-web')==='true';
  function feedback(s, error){status.textContent=s;status.className=error?'error':'';}
  function focusAt(i){
    current=i;
    nodes.forEach(function(n,j){n.classList.toggle('focused',j===i);});
    try{nodes[i].focus({preventScroll:true});}catch(e){nodes[i].focus();}
    var bounds=nodes[i].getBoundingClientRect();
    if(nodes[i].scrollIntoView&&(bounds.bottom>window.innerHeight-12||bounds.top<12)){
      try{nodes[i].scrollIntoView({block:'nearest',inline:'nearest'});}catch(e){nodes[i].scrollIntoView(false);}
    }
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
  function back(){if(web)window.location.replace(demo?'preview':'./');else focusAt(0);}
  function activate(i){
    if(busy)return;
    var n=nodes[i],action=n.getAttribute('data-action');
    if(action==='web-library'){window.location.href=document.body.getAttribute('data-demo')==='true'?'preview-web':'web';return;}
    if(action==='network-test'){window.location.href=demo?'preview-network':'network';return;}
    if(action==='return-forge'){back();return;}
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
    xhr.send(JSON.stringify({action:action,source:web?"web":"home"}));
  }
  nodes.forEach(function(n,i){
    n.addEventListener('focus',function(){current=i;nodes.forEach(function(t,j){t.classList.toggle('focused',j===i);});});
    n.addEventListener('click',function(){focusAt(i);activate(i);});
  });
  document.addEventListener('keydown',function(e){
    var code=e.keyCode;
    if(code>=37&&code<=40){e.preventDefault();nearest(code);}
    else if(code===13){e.preventDefault();if(!e.repeat)activate(current);}
    else if(code===27||code===8||code===461||code===10009||e.key==="BrowserBack"||e.key==="GoBack"){e.preventDefault();if(!e.repeat)back();}
  });
  // Some web runtimes perform history navigation instead of exposing a key event.
  if(web&&window.history&&history.pushState){
    try{history.replaceState({forge:true},'',location.href);history.pushState({forgeWeb:true},'',location.href);
      window.addEventListener('popstate',back);}catch(e){}
  }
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

  // Rotate private photos independently of background theme animation.
  var slides=Array.prototype.slice.call(document.querySelectorAll('.wallpaper-photo'));
  if(slides.length===1)slides[0].classList.add('single-photo');
  if(slides.length>1){
    var slideIndex=0,seconds=Number(document.body.getAttribute('data-photo-interval'))||20;
    setInterval(function(){
      if(document.hidden)return;
      slides[slideIndex].classList.remove('active');
      slideIndex=(slideIndex+1)%slides.length;
      slides[slideIndex].classList.add('active');
    },Math.max(5,Math.min(120,seconds))*1000);
  }

  // Lightweight, distinct animations. No image downloads or external scripts.
  var colors={matrix:['#020906','#37f677','#9affbf'],amber:['#100900','#ffac45','#ffdb91'],ice:['#02090f','#66caff','#c5efff'],violet:['#0c0615','#a66cff','#edbaff'],ember:['#130805','#ff7142','#ffce83'],mono:['#080a0c','#8394a5','#e4e8f0']};
  var palette=colors[theme]||colors.matrix, canvas=document.getElementById('rain'),ctx=canvas.getContext('2d');
  if(!ctx||document.body.getAttribute('data-motion')!=='true')return;
  var quiet=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var w,h,particles=[],drops=[],size,last=0,frame=0;
  var glyphs='0123456789ABCDEF<>+=::/アイカキサシタチナニハヒマミヤユラリワ';
  function rand(n){return Math.random()*n;}
  function reset(){
    w=canvas.width=Math.min(1280,Math.max(640,window.innerWidth));h=canvas.height=Math.round(w*window.innerHeight/Math.max(1,window.innerWidth));
    size=Math.max(12,Math.round(w/86));particles=[];drops=[];
    for(var i=0;i<Math.ceil(w/size);i++)drops.push({y:rand(h),speed:.7+rand(1.5)});
    for(var j=0;j<64;j++)particles.push({x:rand(w),y:rand(h),s:1+rand(4),v:.4+rand(2),a:rand(6.283),phase:rand(6.283)});
    ctx.fillStyle=palette[0];ctx.fillRect(0,0,w,h);
  }
  function line(x,y,X,Y,c,alpha,width){ctx.globalAlpha=alpha;ctx.strokeStyle=c;ctx.lineWidth=width||1;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);ctx.stroke();ctx.globalAlpha=1;}
  function circle(x,y,r,c,alpha){ctx.globalAlpha=alpha;ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();ctx.globalAlpha=1;}
  function matrix(){
    ctx.fillStyle='rgba(2,9,6,.17)';ctx.fillRect(0,0,w,h);ctx.font='bold '+size+'px monospace';
    for(var i=0;i<drops.length;i++){
      var p=drops[i];ctx.globalAlpha=.45+(i/drops.length)*.45;ctx.fillStyle=i%9===0?palette[2]:palette[1];ctx.fillText(glyphs.charAt(Math.floor(rand(glyphs.length))),i*size,p.y);
      p.y+=size*p.speed;if(p.y>h&&Math.random()>.91){p.y=-rand(h*.4);p.speed=.7+rand(1.5);}
    }ctx.globalAlpha=1;
  }
  function amber(t){
    for(var x=0;x<w;x+=w/16)line(x,0,x,h,palette[1],.09);
    for(var y=0;y<h;y+=h/12)line(0,y,w,y,palette[1],.09);
    for(var n=0;n<3;n++){ctx.strokeStyle=n===0?palette[2]:palette[1];ctx.globalAlpha=.65-n*.17;ctx.lineWidth=1.8;ctx.beginPath();
      for(var j=0;j<=96;j++){var px=j*w/96,py=h*(.47+n*.09)+Math.sin(j*.22+t*.75+n)*h*.08+Math.sin(j*.08-t*.4)*h*.06;if(j===0)ctx.moveTo(px,py);else ctx.lineTo(px,py);}ctx.stroke();}
    ctx.globalAlpha=1;var sweep=(t*.09%1)*w;line(sweep,0,sweep,h,palette[2],.55,2);
  }
  function ice(t){
    for(var i=0;i<particles.length;i++){
      var p=particles[i],x=p.x+Math.sin(t+p.phase)*30,y=p.y,r=p.s*2.7;
      ctx.globalAlpha=.3+.5*p.s/5;ctx.strokeStyle=palette[2];ctx.lineWidth=1;ctx.beginPath();for(var j=0;j<6;j++){var a=j*Math.PI/3+p.a+t*.06;ctx.moveTo(x,y);ctx.lineTo(x+Math.cos(a)*r,y+Math.sin(a)*r);}ctx.stroke();ctx.globalAlpha=1;
      p.y+=p.v*.8;if(p.y>h+10){p.y=-10;p.x=rand(w);}
      if(i%4===0)circle(x,y,2,palette[1],.55);
    }
  }
  function violet(t){
    for(var n=0;n<8;n++){
      ctx.strokeStyle=n%3===0?palette[2]:palette[1];ctx.globalAlpha=.13+n*.035;ctx.lineWidth=3+n*1.3;ctx.beginPath();
      for(var i=0;i<=80;i++){var x=i*w/80,y=h*(.37+n*.033)+Math.sin(i*.095+t*.42+n*.21)*h*.18+Math.cos(i*.05-t*.27+n*.09)*h*.09;if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);}ctx.stroke();
    }ctx.globalAlpha=1;
  }
  function ember(t){
    for(var i=0;i<particles.length;i++){
      var p=particles[i],x=p.x+Math.sin(t+p.phase)*24,y=p.y;
      circle(x,y,p.s*2.2,palette[1],.09);circle(x,y,Math.max(1,p.s*.55),palette[2],.55+.25*Math.sin(t*2+p.phase));
      line(x,y,x-Math.sin(t+p.phase)*3,y+8+p.s*3,palette[1],.28,1.2);
      p.y-=p.v*1.3;if(p.y<0){p.y=h+rand(25);p.x=rand(w);}
    }
  }
  function mono(t){
    var cx=w*.72,cy=h*.43;
    for(var k=0;k<7;k++){
      var r=h*(.12+k*.066),a=t*.16*(k%2===0?1:-1)+k*.34;
      ctx.beginPath();ctx.strokeStyle=k%2?palette[1]:palette[2];ctx.globalAlpha=.2+k*.035;ctx.lineWidth=1.3;
      for(var j=0;j<=4;j++){var v=a+j*Math.PI/2,x=cx+Math.cos(v)*r,y=cy+Math.sin(v)*r;if(j===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);}ctx.stroke();ctx.globalAlpha=1;
      circle(cx+Math.cos(a)*r,cy+Math.sin(a)*r,2.6,palette[2],.8);
    }
  }
  var animations={matrix:matrix,amber:amber,ice:ice,violet:violet,ember:ember,mono:mono};
  function paint(ts){
    if(!quiet)requestAnimationFrame(paint);
    if(!quiet&&(document.hidden||ts-last<75))return;last=ts;frame++;
    if(theme!=='matrix'){ctx.fillStyle=palette[0];ctx.fillRect(0,0,w,h);}
    (animations[theme]||matrix)(frame*.075);
  }
  reset();window.addEventListener('resize',function(){reset();if(quiet)paint(100);});
  if(quiet){for(var k=0;k<(theme==='matrix'?14:1);k++)paint(k*100);}else requestAnimationFrame(paint);
})();
