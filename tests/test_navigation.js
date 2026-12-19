'use strict';
// Browser-runtime contract tests with inert DOM/canvas doubles, no network.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const src = fs.readFileSync('web/app.js','utf8');
function run(theme, web, demo, motion, slideCount=0) {
  const events={}, operations={}, replaced=[],intervals=[];
  const slides=Array.from({length:slideCount},(_,i)=>{const classes=new Set(i===0?['active']:[]);return {classes,classList:{add(v){classes.add(v);},remove(v){classes.delete(v);}}};});
  const element={textContent:'',className:'',style:{},classList:{toggle(){}},focus(){},addEventListener(){},getBoundingClientRect(){return {left:0,top:0,width:10,height:10}},getAttribute(){return 'netflix'}};
  const canvas={getContext(){return new Proxy({}, {get(o,key){return (...args)=>{operations[key]=(operations[key]||0)+1;}},set(){return true;}})}};
  const attributes={'data-theme':theme,'data-demo':String(demo),'data-web':String(web),'data-resume':'false','data-motion':String(motion)};
  const document={body:{getAttribute(k){return attributes[k];}},querySelectorAll(selector){return selector==='.wallpaper-photo'?slides:[element];},getElementById(k){return k==='rain'?canvas:element;},addEventListener(k,f){events[k]=f;}};
  const location={href:'http://example.invalid/preview-web',replace(s){replaced.push(s)}};
  const history={replaceState(){},pushState(){}};
  const window={document,location,history,innerWidth:1280,innerHeight:720,matchMedia(){return {matches:true}},addEventListener(k,f){events[k]=f;}};
  vm.runInNewContext(src,{document,window,location,history,setInterval(fn,ms){intervals.push({fn,ms});},requestAnimationFrame(){}});
  return {events,operations,replaced,intervals,slides};
}
for (const [keyCode,key] of [[461,''],[10009,''],[27,'Escape'],[8,'Backspace'],[0,'BrowserBack']]) {
  for (const demo of [true,false]) {
    const {events,replaced}=run('matrix',true,demo,false);
    let prevented=false;
    events.keydown({keyCode,key,preventDefault(){prevented=true}});
    assert.equal(prevented,true);
    assert.deepEqual(replaced,[demo?'preview':'./']);
  }
}
const {events,replaced}=run('matrix',true,false,false);
events.popstate();assert.deepEqual(replaced,['./']);
const signatures = new Set();
for (const theme of ['matrix','amber','ice','violet','ember','mono']) {
  const {operations}=run(theme,false,true,true);
  assert.ok(operations.fillRect>0,theme);
  signatures.add(JSON.stringify(operations));
}
assert.equal(signatures.size,6,'Each theme uses distinct drawing operations.');
assert.deepEqual(run('ice',false,true,false).operations,{});
console.log('Back navigation, all six drawing routines, and motion-off behavior passed.');

const single=run('matrix',false,true,false,1);
assert.ok(single.slides[0].classes.has('single-photo'));
const gallery=run('matrix',false,true,false,3);
const rotate=gallery.intervals.find(x=>x.ms===20000);
assert.ok(rotate);
for(const expected of [1,2,0]){
  rotate.fn();assert.deepEqual(gallery.slides.map(s=>s.classes.has('active')), [0,1,2].map(i=>i===expected));
}
console.log('Single-photo motion and slideshow rotation passed.');
