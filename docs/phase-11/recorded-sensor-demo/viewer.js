import {recordedPresent,controllerDescription,eventsFor,summaryFor,historyFor,rangeFor} from './inspection.mjs';
import * as THREE from 'three';
import {createReferenceLoader} from '../../../js/loader-stage.js';
import {authoredAsset} from '../../../js/authored-assets.js';
import {texture,box,lightRig} from '../../../js/scene-utils.js';
import {createMaterialSurface} from './material.mjs';
import {loadCatalogue,loadRecording,RecordingSelection,snapshot} from './recording.mjs';
import {readLink,linkFor} from './links.mjs';
import {PlaybackLoop} from './playback.mjs';
import {SceneDisposal} from './resources.mjs';
import {command,ghostForecast} from '../qualified-sensor-demo/presentation.mjs';
const $=id=>document.getElementById(id);
const selection=new RecordingSelection((entry,options)=>loadRecording(entry,catalogue,options));
let loader,ghost,pile,receiver,frame,boundRun=null,physicalKey=null,catalogue=null,scene,root,renderer,camera,boundaries,graphicsFailed=true,graphicsError=null,requestedDecision=0,moments=[];
const playback=new PlaybackLoop(requestAnimationFrame,cancelAnimationFrame,advance,graphicsFailure);
const resources=new SceneDisposal();let pageLeft=false;
const catalogueRequest=new AbortController();
function initialiseGraphics(){
scene=new THREE.Scene();scene.background=new THREE.Color('#050a0c');
root=new THREE.Group();root.visible=false;scene.add(root);lightRig(root,22,'mine');
renderer=new THREE.WebGLRenderer({canvas:$('world'),antialias:true,powerPreference:'high-performance'});
renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
camera=new THREE.PerspectiveCamera(42,1,.1,200);boundaries=new THREE.Group();root.add(boundaries);graphicsFailed=false;
}
function fit(){if(graphicsFailed||!renderer||!camera)return;const mobile=innerWidth<=700,rect=$('world').getBoundingClientRect(),panel=$('story').getBoundingClientRect(),controls=$('controls').getBoundingClientRect();const w=innerWidth,h=mobile?rect.height:innerHeight;
renderer.setSize(w,h,false);camera.aspect=w/h;const safe=mobile?{l:12,r:w-12,t:15,b:h-15}:{l:24,r:panel.left-24,t:90,b:controls.top-16};
camera.setViewOffset(w,h,w/2-(safe.l+safe.r)/2,h/2-(safe.t+safe.b)/2,w,h);
const centre=new THREE.Vector3(3.5,1,0),direction=new THREE.Vector3(21,20.5,28).normalize();
const corners=[];for(const x of [-11,18])for(const y of [0,3.4])for(const z of [-6,6])corners.push(new THREE.Vector3(x,y,z));
let lo=5,hi=220;for(let i=0;i<36;i++){const d=(lo+hi)/2;camera.position.copy(centre).addScaledVector(direction,d);camera.lookAt(centre);camera.updateMatrixWorld();camera.updateProjectionMatrix();const p=corners.map(v=>v.clone().project(camera));if(p.every(v=>(v.x+1)*w/2>=safe.l&&(v.x+1)*w/2<=safe.r&&(1-v.y)*h/2>=safe.t&&(1-v.y)*h/2<=safe.b))hi=d;else lo=d;}
render();}
function render(){if(graphicsFailed)return;try{renderer.render(scene,camera);}catch(error){graphicsFailure(Error(`3D rendering failed. Reload the viewer to restore it. ${error.message}`));}}
function rebuild(){while(boundaries.children.length){const o=boundaries.children[0];boundaries.remove(o);o.geometry?.dispose();o.material?.dispose();}const s=frame.state,steel=new THREE.MeshStandardMaterial({color:0x596560,roughness:.8});for(const side of [-1,1])box([2*s[90],.5,.12],[s[88],.25,-s[89]+side*s[91]],steel,boundaries);box([.12,.5,2*s[91]],[s[88]+s[90],.25,-s[89]],steel,boundaries);
for(const b of selection.value.trace.scenario.scene.obstacles)box([b[1]-b[0],2.8,b[3]-b[2]],[(b[0]+b[1])/2,1.4,-(b[2]+b[3])/2],new THREE.MeshStandardMaterial({color:0x8a6d52,roughness:1}),boundaries);}
function controls(){
  const ready=!graphicsFailed&&!!selection.value&&!!loader&&!selection.pending,clock=selection.clock;
  $('recording').disabled=$('forecast-arm').disabled=graphicsFailed||!catalogue||!loader;
  for(const id of ['play','timeline','export','step','pace','show-forecast','moment'])$(id).disabled=!ready;
  for(const id of ['control-mode','sensor-health','forecast-status','outcome'])$(id).setAttribute('aria-live',!ready||!clock.paused?'off':'polite');
  $('clock').setAttribute('aria-live','off');$('story').setAttribute('aria-busy',String(selection.pending));
  if(ready)$('step').disabled=clock.index===selection.value.trace.frames.length-1;
  $('play').textContent=ready&&!clock.paused?'Pause':ready&&clock.index===selection.value.trace.frames.length-1?'Replay recording':'Play recording';
  $('play').setAttribute('aria-pressed',String(ready&&!clock.paused));
  document.body.dataset.loading=String(selection.pending);
  document.body.dataset.ready=String(ready);
}
function draw(){
  controls();const value=selection.value;
  if(graphicsFailed||!value||!loader){if(root)root.visible=false;if(!graphicsFailed&&renderer&&camera)render();$('clock').textContent='0.00 s';$('timeline').value=0;
    physicalKey=null;
    $('permalink').hidden=true;
    $('command-description').textContent='No recorded controller is displayed.';
    $('recording-results').hidden=true;
    $('input-history').hidden=true;$('local-range').hidden=true;
    $('moment').replaceChildren();moments=[];
    $('timeline').max=0;$('timeline').setAttribute('aria-valuetext','No recording loaded');$('description').textContent=selection.pending?'Checking the selected recording.':'Choose a saved run to inspect.';
    [...$('phases').children].forEach(element=>element.setAttribute('aria-current','false'));document.querySelector('.forecast-summary').dataset.error='false';
    for(const id of ['payload','delivered','forecast-position','forecast-speed','forecast-load','forecast-height','forecast-score','forecast-history','identity','decision-count'])$(id).textContent='Not loaded';
    for(let i=0;i<4;i++){$(`proposal-${i}`).textContent=$(`applied-${i}`).textContent='Not loaded';}
    $('control-mode').textContent=selection.pending?'Checking recording':'Recording unavailable';$('control-owner').textContent='No recorded command displayed';$('sensor-health').textContent=$('coverage').textContent=$('range-age').textContent='Not loaded';
    $('forecast-status').textContent=$('forecast-time').textContent='No recorded forecast displayed.';$('input-time').textContent='No recorded input displayed.';$('outcome').textContent='No verified recording loaded.';
    $('source').textContent=selection.pending?'Loading and checking recorded synthetic data.':'Recorded synthetic playback. No live inference.';return;}
  const {trace,entry}=value,{run,frame:display}=snapshot(trace,selection.clock.index);frame=display;root.visible=true;
  if(boundRun!==entry.id){boundRun=entry.id;rebuild();fit();}
  if(graphicsFailed)return;
  const s=frame.state,p=recordedPresent(run,frame),t=run.telemetry;
  const summary=summaryFor(entry);$('recording-results').hidden=false;for(const key of ['available','accepted','compared','highErrors','shortened','note'])$(`summary-${key}`).textContent=summary[key];
  const key=`${entry.id}:${selection.clock.index}`;
  if(physicalKey!==key){loader.apply(s.slice(0,7),frame.wheel_angles_rad,s[7]);pile(s.slice(15,79),s[79],s[80]);receiver(Array(64).fill(s[8]/(s[81]*4*s[90]*s[91])),s[88]-s[90],s[89]-s[91],s[90]/4,s[91]/4);physicalKey=key;showHistory(trace,selection.clock.index);showRange(trace,selection.clock.index);}
  const inspection=ghostForecast(frame.forecast,$('show-forecast').checked);ghost.root.visible=!!inspection;if(inspection)ghost.apply(inspection.pose,frame.wheel_angles_rad,inspection.load);
  $('forecast-status').textContent=p.forecastStatus;$('forecast-time').textContent=p.forecastTime;
  for(const [id,key] of [['forecast-position','positionError'],['forecast-speed','speedError'],['forecast-load','loadError'],['forecast-height','heightError'],['forecast-score','forecastScore'],['forecast-history','forecastHistory']])$(id).textContent=p[key];
  document.querySelector('.forecast-summary').dataset.error=String(p.forecastMiss);
  $('payload').textContent=`${(s[7]/1000).toFixed(2)} t`;$('delivered').textContent=`${(s[8]/1000).toFixed(2)} t`;$('clock').textContent=`${frame.t_s.toFixed(2)} s`;
  $('description').textContent=`${entry.case.family.replaceAll('_',' ')}${entry.case.pattern?`: ${entry.case.pattern.replaceAll('_',' ')}`:''}.`;
  $('command-description').textContent=controllerDescription(trace.source);
  $('source').textContent=`Recorded synthetic execution. ${trace.source==='learned_linear'?'Fitted feedback with conventional planning.':'Conventional feedback and planning.'} No live inference.`;
  $('control-mode').textContent=p.mode;$('control-owner').textContent=p.owner;$('sensor-health').textContent=p.sensor;$('coverage').textContent=p.coverage;$('range-age').textContent=p.age;$('input-time').textContent=p.inputTime;
  const status=document.querySelector('.runtime-status');status.dataset.override=String(p.override);status.dataset.unusable=String(!t.sensor.usable);$('outcome').textContent=!run.playback.finished&&trace.scenario_evaluation.criterion!=='delivery'?'Recorded stop and hold. No delivery scored.':p.outcome;
  for(let i=0;i<4;i++){$(`proposal-${i}`).textContent=command(t.proposal?.[i]);$(`applied-${i}`).textContent=command(t.applied_action?.[i]);}
  $('decision-count').textContent=`Recorded decision ${selection.clock.index} of ${trace.frames.length-1}. Seed ${trace.scenario.seed}.`;
  $('identity').textContent=`Saved member ${entry.id}.json.gz. Recording SHA-256 ${entry.sha256}. Sensor checkpoint SHA-256 ${trace.forecast_checkpoint_sha256}. Runtime receipt SHA-256 ${catalogue.runtime_receipt_sha256}. Sensor study SHA-256 ${trace.sensor_study_sha256}.`;
  $('timeline').max=trace.frames.length-1;$('timeline').value=selection.clock.index;$('timeline').setAttribute('aria-valuetext',`Recorded decision ${selection.clock.index} of ${trace.frames.length-1}, ${frame.t_s.toFixed(2)} seconds`);
  const chosen=moments.find(e=>e.kind===$('moment').value&&e.index===selection.clock.index)||moments.find(e=>e.index===selection.clock.index);$('moment').value=chosen?.kind||'';
  $('permalink').href=linkFor(location.href,{entry,decision:selection.clock.index,pace:selection.clock.pace,showForecast:$('show-forecast').checked});$('permalink').hidden=false;
  [...$('phases').children].forEach((element,index)=>element.setAttribute('aria-current',index===frame.phase?'step':'false'));render();
}
function error(e){selection.clock?.pause();$('error').hidden=false;$('error').textContent=`Recording unavailable. ${e.message}`;$('retry').hidden=false;$('retry').textContent=graphicsFailed||!loader?'Reload viewer':'Retry recording';document.body.dataset.error='true';draw();}
function showRange(trace,index){const grid=rangeFor(trace,index);$('local-range').hidden=false;$('range-note').textContent=grid.reason;$('range-rows').replaceChildren();for(const cell of grid.cells){const tr=document.createElement('tr');for(const value of [`${cell.row+1}, ${cell.col+1}`,cell.predicted_m.toFixed(3),cell.valid?cell.received_m.toFixed(3):'Missing',cell.valid?cell.absolute_error_m.toFixed(3):'Not compared']){const td=document.createElement('td');td.textContent=value;tr.append(td);}$('range-rows').append(tr);}}
function showHistory(trace,index){$('input-history').hidden=false;$('history-rows').replaceChildren();const rows=historyFor(trace,index);$('history-note').textContent=rows.length?'Past/current observations and applied actions, newest first. These are available inputs, not future targets or physical state.':'No forecast inputs had been issued at frame zero.';for(const row of rows){const tr=document.createElement('tr');for(const value of [row.time_s.toFixed(1),row.speed_m_s.toFixed(3),row.carried_kg.toFixed(2),row.range_age_s.toFixed(2),String(row.valid_cells),row.action.map(command).join(' ')]){const td=document.createElement('td');td.textContent=value;tr.append(td);}$('history-rows').append(tr);}}
function graphicsFailure(reason){graphicsFailed=true;catalogueRequest.abort(reason);selection.clear();playback.stop();graphicsError=reason;error(reason);}
function graphicsLoss(event){event.preventDefault();graphicsFailure(Error('The 3D graphics context was lost. Playback stopped. Reload the viewer to restore it.'));}
function leave(){if(pageLeft)return;pageLeft=true;graphicsFailure(Error('The viewer was left. Reload it to inspect recordings again.'));resources.release(root,renderer);root?.clear?.();loader=ghost=pile=receiver=frame=scene=root=renderer=camera=boundaries=catalogue=null;}
async function choose(decision=0){
  if(graphicsFailed)return;
  playback.stop();
  requestedDecision=decision;
  $('error').hidden=$('retry').hidden=true;document.body.dataset.error='false';
  const entry=catalogue.entries.find(e=>e.id===`${$('recording').value}-${$('forecast-arm').value}`);
  try{const pending=selection.select(entry);draw();const loaded=await pending;if(!loaded||graphicsFailed)return;selection.clock.setPace(Number($('pace').value));selection.clock.seek(decision);moments=eventsFor(loaded.trace);$('moment').replaceChildren();const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Choose a recorded moment';$('moment').append(placeholder);for(const event of moments){const option=document.createElement('option');option.value=event.kind;option.textContent=`${event.label} / decision ${event.index}`;$('moment').append(option);}boundRun=null;draw();}
  catch(e){error(e);}
}
function download(){playback.stop();const {raw,entry}=selection.download();draw();const url=URL.createObjectURL(new Blob([raw],{type:'application/gzip'})),link=document.createElement('a');link.href=url;link.download=`kessel-recorded-${entry.id}.json.gz`;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
async function start(){
  try{
    initialiseGraphics();
    catalogue=await loadCatalogue(undefined,undefined,{signal:catalogueRequest.signal});if(graphicsFailed)return;$('recording').replaceChildren();
    for(const entry of catalogue.entries.filter(e=>e.forecasts_enabled)){const option=document.createElement('option');option.value=entry.pair;option.textContent=`${entry.case.family.replaceAll('_',' ')} / ${entry.case.source==='reference'?'reference':'fitted'}${entry.case.pattern?' / '+entry.case.pattern.replaceAll('_',' '):''}`;$('recording').append(option);}
    const response=await fetch('data/experience.json');if(!response.ok)throw Error('Scene configuration unavailable');const config=await response.json();
    if(graphicsFailed)return;
    const [ore,floor,model,asset]=await Promise.all([texture(config.assets.ore),texture(config.assets.floor,8),fetch(config.assets.loader).then(r=>{if(!r.ok)throw Error('Loader model unavailable');return r.json();}),authoredAsset(config.visuals.authored.reference_loader)]);
    if(graphicsFailed)return;
    loader=createReferenceLoader(model,ore,asset);root.add(loader.root);ghost=createReferenceLoader(model,ore,asset?.clone()||null);ghost.root.traverse(o=>{if(o.isMesh){o.material=new THREE.MeshBasicMaterial({color:0xd6a867,wireframe:true,transparent:true,opacity:.6,depthTest:false});o.renderOrder=2;}});ghost.root.visible=false;root.add(ghost.root);pile=createMaterialSurface(THREE,root,ore,0xb1a08a);receiver=createMaterialSurface(THREE,root,ore,0xa99c86);
    const ground=new THREE.Mesh(new THREE.PlaneGeometry(36,14),new THREE.MeshStandardMaterial({map:floor,color:0x67736d,roughness:1}));ground.rotation.x=-Math.PI/2;ground.position.set(3,-.012,0);ground.receiveShadow=true;root.add(ground);
    await document.fonts.ready;if(graphicsFailed)return;
    const link=readLink(location.href,catalogue);$('recording').value=link.entry.pair;$('forecast-arm').value=link.entry.forecasts_enabled?'on':'off';$('pace').value=String(link.pace);$('show-forecast').checked=link.showForecast;
    await choose(link.decision);document.body.dataset.ready=String(!graphicsFailed&&!!selection.value);
  }catch(e){if(!graphicsError)error(e);}
}
$('recording').onchange=()=>choose();$('forecast-arm').onchange=()=>choose(selection.clock?.index??requestedDecision);$('retry').onclick=()=>!graphicsFailed&&catalogue&&loader?choose(requestedDecision):location.reload();$('show-forecast').onchange=draw;
$('timeline').oninput=()=>{playback.stop();selection.clock?.seek(Number($('timeline').value));draw();};$('step').onclick=()=>{playback.stop();selection.clock?.step();draw();};
$('moment').onchange=()=>{const event=moments.find(e=>e.kind===$('moment').value);if(event){playback.stop();selection.clock?.seek(event.index);draw();}};
$('play').onclick=()=>{const c=selection.clock;if(!c)return;if(c.paused){c.play();playback.start();}else{c.pause();playback.stop();}draw();};$('pace').onchange=()=>{selection.clock?.setPace(Number($('pace').value));draw();};$('export').onclick=download;
addEventListener('resize',fit);document.addEventListener('visibilitychange',()=>{if(document.hidden){playback.stop();selection.clock?.pause();draw();}});matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change',()=>{playback.stop();selection.clock?.pause();draw();});
$('world').addEventListener('webglcontextlost',graphicsLoss);
addEventListener('pagehide',leave);addEventListener('pageshow',()=>{if(pageLeft)error(graphicsError);});
function advance(dt){const c=selection.clock;if(graphicsFailed||document.hidden||!c||c.paused)return false;const index=c.index;c.update(dt);if(c.index!==index||c.paused)draw();return !c.paused&&!graphicsFailed;}
start();
