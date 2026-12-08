import {recordedPresent,controllerDescription,eventsFor,summaryFor,historyFor,rangeFor} from '../../docs/phase-11/recorded-sensor-demo/inspection.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import vm from 'node:vm';
import {RecordingSelection,snapshot} from '../../docs/phase-11/recorded-sensor-demo/recording.mjs';
import {readLink,linkFor} from '../../docs/phase-11/recorded-sensor-demo/links.mjs';
import {PlaybackLoop} from '../../docs/phase-11/recorded-sensor-demo/playback.mjs';
import {SceneDisposal} from '../../docs/phase-11/recorded-sensor-demo/resources.mjs';
import {present,command,ghostForecast} from '../../docs/phase-11/qualified-sensor-demo/presentation.mjs';

const base=new URL('../../docs/phase-11/recorded-sensor-demo/',import.meta.url);
const catalogue=JSON.parse(readFileSync(new URL('catalogue.json',base))),entry=catalogue.entries.find(e=>e.id==='00-on');
const raw=readFileSync(new URL(entry.file,base)),trace=JSON.parse(gunzipSync(raw));
// Evaluate the actual viewer entry point with its imported hardware dependencies
// injected below. This creates no browser, WebGL context, socket or animation loop.
const source=readFileSync(new URL('viewer.js',base),'utf8').replace(/^import [^\n]+\n/gm,'');
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const settle=()=>new Promise(resolve=>setImmediate(resolve));

function recordingFor(selected){const bytes=readFileSync(new URL(selected.file,base));return {trace:JSON.parse(gunzipSync(bytes)),raw:bytes,entry:selected};}
function harness({failGraphics=false,loadCatalogue=async()=>catalogue,loadRecording=async selected=>recordingFor(selected),href='https://example.test/docs/phase-11/recorded-sensor-demo/'}={}){
  const events=new Map(),frames=new Map(),elements=new Map(),blobs=new Map(),downloads=[];let nextFrame=0,reloads=0,fetches=0,loaderCalls=0,materialCalls=0,rigs=0,renderFailure=false,blobId=0;
  class Element{
    constructor(id=''){this.id=id;this.value=id==='forecast-arm'?'on':id==='pace'?'1':'0';this.children=[];this.dataset={};this.attributes={};this.handlers={};this.checked=true;this.hidden=false;this.textContent='';}
    addEventListener(name,callback){this.handlers[name]=callback;}
    setAttribute(name,value){this.attributes[name]=value;}
    replaceChildren(){this.children=[];this.value='';}
    append(child){this.children.push(child);if(this.value==='')this.value=child.value;}
    click(){if(this.download)downloads.push({name:this.download,blob:blobs.get(this.href)});}
    remove(){}
    getBoundingClientRect(){return {left:this.id==='story'?900:0,top:this.id==='controls'?600:0,height:800};}
  }
  const html=readFileSync(new URL('index.html',base),'utf8');for(const [tag,id] of html.matchAll(/<[^>]+\bid="([^"]+)"[^>]*>/g)){const node=new Element(id);node.hidden=/\shidden(?:\s|>)/.test(tag);node.disabled=/\sdisabled(?:\s|>)/.test(tag);elements.set(id,node);}
  elements.get('phases').children=Array.from({length:5},()=>new Element());
  const body=new Element(),document={body,hidden:false,fonts:{ready:Promise.resolve()},getElementById:id=>elements.get(id),querySelector:name=>{if(!elements.has(name))elements.set(name,new Element(name));return elements.get(name);},createElement:()=>new Element(),addEventListener:(name,callback)=>events.set(name,callback)};
  class Vector{
    constructor(x=0,y=0,z=0){Object.assign(this,{x,y,z});}
    normalize(){return this;}copy(){return this;}addScaledVector(){return this;}clone(){return new Vector();}project(){return new Vector();}set(){return this;}
  }
  class Group{constructor(){this.children=[];this.position=new Vector();this.rotation={};}add(o){this.children.push(o);}remove(o){this.children.splice(this.children.indexOf(o),1);}traverse(fn){fn(this);}}
  class Geometry{dispose(){}setAttribute(){}computeVertexNormals(){}}
  class Material{dispose(){}}
  class Mesh extends Group{constructor(geometry,material){super();this.geometry=geometry;this.material=material;}}
  class Camera{constructor(){this.position=new Vector();}setViewOffset(){}lookAt(){}updateMatrixWorld(){}updateProjectionMatrix(){}}
  class Renderer{constructor(){if(failGraphics)throw Error('WebGL unavailable');this.shadowMap={};}setPixelRatio(){}setSize(){}render(){if(renderFailure)throw Error('draw unavailable');}}
  const THREE={Scene:Group,Group,Color:class{},WebGLRenderer:Renderer,PerspectiveCamera:Camera,Vector3:Vector,Mesh,BufferGeometry:Geometry,PlaneGeometry:Geometry,Float32BufferAttribute:class{},MeshStandardMaterial:Material,MeshBasicMaterial:Material};
  const sandbox={recordedPresent,controllerDescription,eventsFor,summaryFor,historyFor,rangeFor,THREE,RecordingSelection,snapshot,readLink,linkFor,PlaybackLoop,SceneDisposal,loadCatalogue,loadRecording:(e,c,options)=>loadRecording(e,options),present,command,ghostForecast,
    lightRig(){},box(size,position,material,parent){parent.add(new Mesh(new Geometry(),material));},createMaterialSurface:()=>()=>{materialCalls++;},
    createReferenceLoader:()=>{const solid=rigs++===0;return {root:new Group(),apply(){if(solid)loaderCalls++;}};},texture:async()=>null,authoredAsset:async()=>null,
    fetch:async()=>{fetches++;return {ok:true,json:async()=>({assets:{ore:'ore',floor:'floor',loader:'loader'},visuals:{authored:{reference_loader:'rig'}}})};},
    document,innerWidth:1280,innerHeight:800,devicePixelRatio:1,Float32Array,URL:{createObjectURL(blob){const id=`blob:in-process-${++blobId}`;blobs.set(id,blob);return id;},revokeObjectURL(id){blobs.delete(id);}},Blob,AbortController,setTimeout:fn=>{fn();return 0;},
    addEventListener:(name,callback)=>events.set(name,callback),matchMedia:()=>({addEventListener:(name,callback)=>events.set('motion',callback)}),
    location:{href,reload(){reloads++;}},requestAnimationFrame:callback=>{frames.set(++nextFrame,callback);return nextFrame;},cancelAnimationFrame:id=>frames.delete(id)};
  const context=vm.createContext(sandbox);let uncaught=null;try{vm.runInContext(source,context,{timeout:1000});}catch(error){uncaught=error;}
  return {elements,frames,events,document,uncaught,downloads,failRender(){renderFailure=true;},get reloads(){return reloads;},get fetches(){return fetches;},get loaderCalls(){return loaderCalls;},get materialCalls(){return materialCalls;},loss(){let prevented=false;elements.get('world').handlers.webglcontextlost?.({preventDefault(){prevented=true;}});return prevented;}};
}

test('renderer startup failure becomes an accessible paused error without an animation loop',async()=>{
  const h=harness({failGraphics:true});await settle();assert.equal(h.uncaught,null);
  assert.equal(h.elements.get('error').hidden,false);assert.match(h.elements.get('error').textContent,/WebGL unavailable/);
  assert.equal(h.elements.get('play').disabled,true);assert.equal(h.frames.size,0);assert.equal(h.document.body.dataset.ready,'false');
  h.elements.get('retry').onclick();assert.equal(h.reloads,1);
});

test('context loss clears active playback and leaves recovery to an explicit reload',async()=>{
  const h=harness();await settle();assert.equal(h.uncaught,null);assert.equal(h.document.body.dataset.ready,'true');
  h.elements.get('play').onclick();assert.equal(h.elements.get('play').textContent,'Pause');assert.equal(h.frames.size,1);
  const lateTick=[...h.frames.values()][0];assert.equal(h.loss(),true);assert.equal(h.frames.size,0);
  assert.equal(h.elements.get('play').disabled,true);assert.equal(h.elements.get('export').disabled,true);assert.equal(h.elements.get('recording').disabled,true);
  assert.equal(h.document.body.dataset.ready,'false');assert.match(h.elements.get('error').textContent,/graphics|3D|context/i);
  assert.equal(h.elements.get('permalink').hidden,true);
  assert.equal(h.elements.get('command-description').textContent,'No recorded controller is displayed.');
  lateTick(1000);assert.equal(h.frames.size,0);assert.equal(h.elements.get('payload').textContent,'Not loaded');
  assert.equal(h.reloads,0);h.elements.get('retry').onclick();assert.equal(h.reloads,1);
});

test('context loss while the catalogue loads cannot start later scene or recording work',async()=>{
  const pending=deferred();let loads=0;const h=harness({loadCatalogue:()=>pending.promise,loadRecording:async()=>{loads++;return {trace,raw,entry};}});
  assert.equal(h.loss(),true);pending.resolve(catalogue);await settle();assert.equal(loads,0);assert.equal(h.fetches,0);
  assert.equal(h.frames.size,0);assert.equal(h.document.body.dataset.ready,'false');assert.equal(h.elements.get('play').disabled,true);
});

test('a recording resolving after context loss is discarded and its request is cancelled',async()=>{
  const pending=deferred();let signal;const h=harness({loadRecording:(e,options)=>{signal=options.signal;return pending.promise;}});
  await settle();assert.ok(signal);assert.equal(signal.aborted,false);assert.equal(h.loss(),true);assert.equal(signal.aborted,true);
  pending.resolve({trace,raw,entry});await settle();assert.equal(h.frames.size,0);assert.equal(h.document.body.dataset.ready,'false');
  assert.equal(h.elements.get('payload').textContent,'Not loaded');assert.equal(h.elements.get('play').disabled,true);
});

test('a late catalogue failure cannot replace the graphics-loss recovery message',async()=>{
  const pending=deferred(),h=harness({loadCatalogue:()=>pending.promise});h.loss();const message=h.elements.get('error').textContent;
  pending.reject(Error('late network failure'));await settle();assert.equal(h.elements.get('error').textContent,message);
  assert.equal(h.frames.size,0);assert.equal(h.reloads,0);
});

test('an exact decision link restores the recording, pace and visibility while paused',async()=>{
  const h=harness({href:'https://example.test/docs/phase-11/recorded-sensor-demo/?recording=00-off&decision=7&pace=2&forecast=hide'});await settle();
  assert.equal(h.uncaught,null);assert.equal(h.document.body.dataset.ready,'true');assert.equal(h.elements.get('forecast-arm').value,'off');
  assert.equal(Number(h.elements.get('timeline').value),7);assert.equal(h.elements.get('pace').value,'2');assert.equal(h.elements.get('show-forecast').checked,false);
  assert.equal(h.elements.get('play').textContent,'Play recording');assert.equal(h.elements.get('permalink').hidden,false);
  const link=readLink(h.elements.get('permalink').href,catalogue);assert.equal(link.entry.id,'00-off');assert.equal(link.decision,7);assert.equal(link.showForecast,false);
});

test('a terminal decision link stays at the terminal frame until explicit replay',async()=>{
  const last=trace.frames.length-1,h=harness({href:`https://example.test/docs/phase-11/recorded-sensor-demo/?decision=${last}`});await settle();
  assert.equal(Number(h.elements.get('timeline').value),last);assert.equal(h.elements.get('play').textContent,'Replay recording');assert.equal(h.elements.get('step').disabled,true);
  h.elements.get('play').onclick();assert.equal(Number(h.elements.get('timeline').value),0);assert.equal(h.elements.get('play').textContent,'Pause');
});

test('invalid links display no recording and allow explicit selection recovery',async()=>{
  let loads=0;const h=harness({href:'https://example.test/docs/phase-11/recorded-sensor-demo/?decision=9999',loadRecording:async selected=>{loads++;return recordingFor(selected);}});await settle();
  assert.equal(loads,0);assert.equal(h.document.body.dataset.ready,'false');assert.match(h.elements.get('error').textContent,/Invalid recording link/);assert.equal(h.elements.get('permalink').hidden,true);
  await h.elements.get('retry').onclick();assert.equal(loads,1);assert.equal(h.document.body.dataset.ready,'true');assert.equal(Number(h.elements.get('timeline').value),0);
  assert.equal(readLink(h.elements.get('permalink').href,catalogue).decision,0);assert.equal(h.reloads,0);
});

test('retry after a failed linked download retains its requested decision',async()=>{
  let loads=0;const h=harness({href:'https://example.test/docs/phase-11/recorded-sensor-demo/?decision=7&pace=2',loadRecording:async selected=>{if(!loads++)throw Error('download unavailable');return recordingFor(selected);}});await settle();
  assert.equal(h.document.body.dataset.ready,'false');assert.equal(h.elements.get('permalink').hidden,true);
  await h.elements.get('retry').onclick();assert.equal(Number(h.elements.get('timeline').value),7);assert.equal(h.elements.get('pace').value,'2');assert.equal(h.elements.get('play').textContent,'Play recording');
});

test('a late linked selection cannot change the replacement recording or its share link',async()=>{
  const pending=deferred();const h=harness({href:'https://example.test/docs/phase-11/recorded-sensor-demo/?decision=7',loadRecording:async selected=>selected.id==='00-on'?pending.promise:recordingFor(selected)});await settle();
  h.elements.get('recording').value='13';await h.elements.get('recording').onchange();
  assert.equal(readLink(h.elements.get('permalink').href,catalogue).entry.id,'13-on');assert.equal(Number(h.elements.get('timeline').value),0);
  pending.resolve({trace,raw,entry});await settle();assert.equal(readLink(h.elements.get('permalink').href,catalogue).entry.id,'13-on');assert.equal(Number(h.elements.get('timeline').value),0);
});

test('paused, seek, hidden and reduced-motion paths leave no recurring callbacks',async()=>{
  const h=harness();await settle();assert.equal(h.frames.size,0);
  h.elements.get('play').onclick();assert.equal(h.frames.size,1);h.elements.get('play').onclick();assert.equal(h.frames.size,0);
  h.elements.get('play').onclick();h.elements.get('timeline').value='7';h.elements.get('timeline').oninput();assert.equal(h.frames.size,0);
  h.elements.get('play').onclick();h.document.hidden=true;h.events.get('visibilitychange')();assert.equal(h.frames.size,0);h.document.hidden=false;h.events.get('visibilitychange')();assert.equal(h.frames.size,0);
  h.elements.get('play').onclick();h.events.get('motion')();assert.equal(h.frames.size,0);
});

test('nonphysical controls do not rebuild unchanged recorded material or loader state',async()=>{
  const h=harness();await settle();assert.equal(h.loaderCalls,1);assert.equal(h.materialCalls,2);
  h.elements.get('show-forecast').checked=false;h.elements.get('show-forecast').onchange();h.elements.get('pace').value='2';h.elements.get('pace').onchange();
  h.elements.get('play').onclick();h.elements.get('play').onclick();assert.equal(h.loaderCalls,1);assert.equal(h.materialCalls,2);
  h.elements.get('step').onclick();assert.equal(h.loaderCalls,2);assert.equal(h.materialCalls,4);
});

test('render failures during playback and resize clear data without recursive recovery errors',async()=>{
  for(const trigger of ['play','resize']){const h=harness();await settle();h.failRender();assert.doesNotThrow(()=>trigger==='play'?h.elements.get('play').onclick():h.events.get('resize')());assert.equal(h.frames.size,0);assert.equal(h.document.body.dataset.ready,'false');assert.equal(h.elements.get('permalink').hidden,true);assert.match(h.elements.get('error').textContent,/rendering failed/);assert.equal(h.reloads,0);}
});

test('page leave cancels active work and restored pages require explicit recovery',async()=>{
 const h=harness();await settle();h.elements.get('play').onclick();assert.equal(h.frames.size,1);h.events.get('pagehide')();h.events.get('pagehide')();assert.equal(h.frames.size,0);assert.equal(h.document.body.dataset.ready,'false');assert.equal(h.elements.get('permalink').hidden,true);h.events.get('pageshow')();assert.equal(h.frames.size,0);assert.equal(h.reloads,0);assert.equal(h.elements.get('play').disabled,true);h.elements.get('retry').onclick();assert.equal(h.reloads,1);
});

test('continuous playback quiets live regions and paused inspection restores announcements',async()=>{
  const h=harness();await settle();for(const id of ['control-mode','sensor-health','forecast-status','outcome'])assert.equal(h.elements.get(id).attributes['aria-live'],'polite');
  h.elements.get('play').onclick();for(const id of ['control-mode','sensor-health','forecast-status','outcome'])assert.equal(h.elements.get(id).attributes['aria-live'],'off');
  h.elements.get('step').onclick();assert.equal(h.elements.get('forecast-status').attributes['aria-live'],'polite');assert.equal(h.elements.get('clock').attributes['aria-live'],'off');
  h.loss();assert.equal(h.elements.get('pace').disabled,true);assert.equal(h.elements.get('show-forecast').disabled,true);
});

test('recorded moment jumps pause at exact saved facts and update the decision link',async()=>{const h=harness();await settle();h.elements.get('play').onclick();h.elements.get('moment').value='pickup';h.elements.get('moment').onchange();const event=eventsFor(trace).find(e=>e.kind==='pickup');assert.equal(Number(h.elements.get('timeline').value),event.index);assert.equal(h.frames.size,0);assert.equal(readLink(h.elements.get('permalink').href,catalogue).decision,event.index);h.loss();assert.equal(h.elements.get('moment').disabled,true);});

test('paired forecast arms preserve the exact decision while scenario changes start at zero',async()=>{const h=harness();await settle();h.elements.get('timeline').value='7';h.elements.get('timeline').oninput();h.elements.get('forecast-arm').value='off';await h.elements.get('forecast-arm').onchange();assert.equal(Number(h.elements.get('timeline').value),7);assert.equal(h.frames.size,0);assert.equal(readLink(h.elements.get('permalink').href,catalogue).entry.id,'00-off');h.elements.get('recording').value='13';await h.elements.get('recording').onchange();assert.equal(Number(h.elements.get('timeline').value),0);});

test('all forty cases complete headless inspection, paired comparison, sharing and exact-byte download journeys',async()=>{
 for(const entry of catalogue.entries){const h=harness({href:`https://example.test/docs/phase-11/recorded-sensor-demo/?recording=${entry.id}`});await settle();assert.equal(h.document.body.dataset.ready,'true');assert.equal(h.frames.size,0);assert.equal(h.elements.get('summary-available').textContent,summaryFor(entry).available);
  const moments=eventsFor(recordingFor(entry).trace),event=moments.find(e=>e.kind==='miss')||moments.find(e=>e.kind==='pickup')||moments[0];h.elements.get('moment').value=event.kind;h.elements.get('moment').onchange();assert.equal(Number(h.elements.get('timeline').value),event.index);assert.ok(h.elements.get('history-rows').children.length<=6);
  const other=entry.id.endsWith('on')?'off':'on';h.elements.get('forecast-arm').value=other;await h.elements.get('forecast-arm').onchange();assert.equal(Number(h.elements.get('timeline').value),event.index);assert.equal(h.frames.size,0);
  const linked=readLink(h.elements.get('permalink').href,catalogue);assert.equal(linked.entry.id,`${entry.pair}-${other}`);h.elements.get('export').onclick();assert.equal(h.downloads.length,1);assert.deepEqual(new Uint8Array(await h.downloads[0].blob.arrayBuffer()),new Uint8Array(readFileSync(new URL(linked.entry.file,base))));
  h.elements.get('timeline').value=String(entry.frames-1);h.elements.get('timeline').oninput();assert.equal(h.elements.get('play').textContent,'Replay recording');assert.equal(h.frames.size,0);h.events.get('pagehide')();assert.equal(h.elements.get('permalink').hidden,true);
 }
});
