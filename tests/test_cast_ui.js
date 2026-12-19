'use strict';
// DOM doubles: no actual media playback, popup, network or TV connection.
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
function element(){
  const events={};
  return {events,children:[],dataset:{},value:'',selectedIndex:0,disabled:false,hidden:false,
    classList:{toggle(){}},addEventListener(type,fn){events[type]=fn;},appendChild(n){this.children.push(n);},
    get options(){return this.children;},set textContent(v){this.text=v;if(!v)this.children=[];},get textContent(){return this.text;},
    pause(){},removeAttribute(k){delete this[k];},load(){},click(){if(events.click)events.click.call(this);}};
}
const elements={},get=id=>elements[id]||(elements[id]=element()),nav=element(),windows=[],requests=[];
let picker=0;
get('castVideo').webkitShowPlaybackTargetPicker=()=>picker++;
get('castMime').value='video/mp4';
const state={ok:true,paired:true,google_cast:true,state:'idle',media:null,websites:[{id:'one',label:'Example',url:'https://example.com/page'},{id:'two',label:'Second',url:'https://example.org/other'}]};
const ctx={document:{getElementById:get,querySelector(){return nav;},createElement:element},URL,window:{open(...args){windows.push(args);}},setInterval(){},
  fetch(path,options){requests.push([path,options]);return Promise.resolve({ok:true,json:()=>Promise.resolve(path.endsWith('/state')?state:{ok:true,message:'Requested'})});}};
vm.runInNewContext(fs.readFileSync('web/cast.js','utf8'),ctx);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
  nav.click();await tick();
  assert.equal(get('castBookmark').options.length,3);
  get('castBookmark').selectedIndex=2;get('castBookmark').events.change.call(get('castBookmark'));
  assert.equal(get('castPage').value,'https://example.org/other');
  get('castWindow').click();assert.equal(windows[0][0],'https://example.org/other');assert.ok(windows[0][2].includes('noopener,noreferrer'));
  get('castPage').value='javascript:alert(1)';get('castWindow').click();assert.equal(windows.length,1);
  get('castMediaUrl').value='https://example.org/movie.mp4';get('castLoad').click();
  assert.equal(get('castVideo').src,'https://example.org/movie.mp4');assert.equal(get('castGoogle').disabled,false);assert.equal(get('castTVPlayer').disabled,true);
  get('castVideo').events.webkitplaybacktargetavailabilitychanged({availability:'available'});
  assert.equal(get('castAirPlay').disabled,false);get('castAirPlay').click();assert.equal(picker,1);
  get('castGoogle').click();await tick();
  assert.ok(requests.some(([p,o])=>p==='studio/cast/start'&&JSON.parse(o.body).url==='https://example.org/movie.mp4'));
  console.log('Forge Cast UI: saved-page picker, isolated popup, URL validation, AirPlay picker, and explicit Google Cast request passed.');
})().catch(err=>{console.error(err);process.exitCode=1;});
