(function(){
  'use strict';
  var video=document.getElementById('media'),status=document.getElementById('status'),buttons=Array.prototype.slice.call(document.querySelectorAll('footer button')),i=0;
  function focus(n){i=(n+buttons.length)%buttons.length;buttons[i].focus();}
  function home(){video.pause();window.location.replace('../');}
  function toggle(){if(video.paused){var p=video.play();if(p&&p.catch)p.catch(function(){status.textContent='Press Play again or try a compatible MP4/MP3.';});}else video.pause();}
  buttons[0].addEventListener('click',toggle);
  buttons[1].addEventListener('click',function(){if(isFinite(video.duration))video.currentTime=Math.max(0,video.currentTime-10);});
  buttons[2].addEventListener('click',function(){if(isFinite(video.duration))video.currentTime=Math.min(video.duration,video.currentTime+10);});
  buttons[3].addEventListener('click',home);
  video.addEventListener('error',function(){status.textContent='Media unavailable or format unsupported. Return to Forge.';});
  video.addEventListener('playing',function(){status.textContent='Playing · Use arrows and OK for controls.';});
  video.addEventListener('pause',function(){status.textContent='Paused.';});
  document.addEventListener('keydown',function(e){
    var k=e.keyCode;
    if(k===37||k===39){e.preventDefault();focus(i+(k===37?-1:1));}
    else if(k===38||k===40){e.preventDefault();focus(i);}
    else if(k===13){e.preventDefault();if(!e.repeat)buttons[i].click();}
    else if(k===8||k===27||k===461||k===10009||e.key==='BrowserBack'||e.key==='GoBack'){e.preventDefault();home();}
  });
  focus(0);
})();
