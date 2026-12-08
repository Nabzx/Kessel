import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gzipSync,gunzipSync} from 'node:zlib';
import {validateCatalogue,validateTrace,loadCatalogue,loadRecording,digest,snapshot,ReplayClock,RecordingSelection} from '../../docs/phase-11/recorded-sensor-demo/recording.mjs';
import {present,ghostForecast} from '../../docs/phase-11/qualified-sensor-demo/presentation.mjs';
const root=new URL('../../docs/phase-11/recorded-sensor-demo/',import.meta.url),base=new URL('https://example.test/recorded/');
const catalogue=JSON.parse(readFileSync(new URL('catalogue.json',root))),raw=entry=>readFileSync(new URL(entry.file,root));
const trace=entry=>JSON.parse(gunzipSync(raw(entry))),entry=catalogue.entries.find(e=>e.id==='00-on'),nominal=trace(entry);
const fetcher=async url=>new Response(readFileSync(new URL(new URL(url).pathname.replace('/recorded/',''),root)));
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};

test('all forty exact packaged recordings pass the independent browser contract',()=>{
  validateCatalogue(catalogue);
  const totals={decisions:0,accepted_measured:0,accepted_measured_high_error:0,partial_withheld:0};
  for(const e of catalogue.entries){const v=validateTrace(trace(e),e,catalogue);assert.equal(v.forecasts_enabled,e.forecasts_enabled);for(const k in totals)totals[k]+=e.counts[k];}
  assert.deepEqual(totals,{decisions:8762,accepted_measured:2859,accepted_measured_high_error:118,partial_withheld:8});
  for(let i=0;i<20;i++){const pair=String(i).padStart(2,'0'),off=trace(catalogue.entries.find(e=>e.id===pair+'-off')),on=trace(catalogue.entries.find(e=>e.id===pair+'-on'));assert.deepEqual(off.frames.map(f=>f.state),on.frames.map(f=>f.state));assert.deepEqual(off.frames.map(f=>f.action),on.frames.map(f=>f.action));}
});
test('snapshot uses the previous issued forecast and commands at each exact displayed state',()=>{
  const zero=snapshot(nominal,0);assert.equal(zero.frame.forecast,null);assert.equal(zero.frame.last_action,null);assert.equal(zero.run.telemetry.applied_action,null);
  const one=snapshot(nominal,1);assert.equal(one.frame.state,nominal.frames[1].state);assert.equal(one.frame.forecast,nominal.frames[0].forecast);assert.equal(one.record,nominal.frames[0]);assert.equal(one.run.telemetry.applied_action,nominal.frames[0].action);
  assert.match(present(one.run,one.frame).forecastStatus,/measured error exceeds/);assert.ok(ghostForecast(one.frame.forecast));
  const end=snapshot(nominal,nominal.frames.length-1);assert.equal(end.run.playback.finished,true);assert.equal(end.frame.forecast.measured_error,null);assert.equal(ghostForecast(end.frame.forecast),null);
  const hold=trace(catalogue.entries.find(e=>e.id==='14-on')),held=snapshot(hold,hold.frames.length-1);assert.match(present(held.run,held.frame).outcome,/no-progress stop/);assert.equal(held.run.outcome.delivered_kg,0);
  assert.throws(()=>snapshot(nominal,.5),/decision/);
});
test('pause, seek, pace and terminal playback never invent or loop recorded frames',()=>{
  const clock=new ReplayClock(nominal);assert.equal(clock.update(100).index,0);assert.equal(clock.paused,true);
  clock.play();assert.equal(clock.update(.11).index,1);assert.equal(clock.update(0).frame.state,nominal.frames[1].state);
  clock.setPace(2);assert.equal(clock.update(.1).index,3);clock.seek(10);assert.equal(clock.paused,true);assert.equal(clock.update(20).index,10);assert.equal(clock.step().index,11);
  clock.play();assert.equal(clock.update(1000).index,nominal.frames.length-1);assert.equal(clock.paused,true);clock.update(100);assert.equal(clock.index,nominal.frames.length-1);
  clock.play();assert.equal(clock.index,0);assert.equal(clock.paused,false);assert.throws(()=>clock.setPace(3),/pace/);assert.throws(()=>clock.update(-1),/interval/);
});
test('stale successes and failures cannot replace the newly selected recording',async()=>{
  const a=deferred(),b=deferred(),selection=new RecordingSelection(e=>e.id==='a'?a.promise:b.promise);
  const old=selection.select({id:'a'}),next=selection.select({id:'b'});b.resolve({trace:nominal,raw:raw(entry),entry});await next;a.resolve({trace:nominal,raw:new Uint8Array(),entry:{id:'a'}});assert.equal(await old,null);assert.equal(selection.value.entry,entry);assert.equal(selection.clock.paused,true);
  const failed=deferred();selection.load=()=>failed.promise;selection.clock.play();const pending=selection.select({id:'failed'});assert.equal(selection.value,null);assert.equal(selection.clock,null);failed.reject(Error('checksum'));await assert.rejects(pending,/checksum/);assert.equal(selection.value,null);assert.equal(selection.pending,false);
  const c=deferred(),d=deferred();selection.load=e=>e.id==='c'?c.promise:d.promise;const stale=selection.select({id:'c'}),current=selection.select({id:'d'});d.resolve({trace:nominal,raw:raw(entry),entry});await current;c.reject(Error('old failure'));assert.equal(await stale,null);assert.equal(selection.value.entry,entry);
  selection.clock.play();assert.deepEqual(selection.download().raw,raw(entry));assert.equal(selection.clock.paused,true);
});
test('static loading checks catalogue and compressed trace integrity before display',async()=>{
  const c=await loadCatalogue(base,fetcher);const loaded=await loadRecording(c.entries.find(e=>e.id===entry.id),c,{base,fetcher});assert.deepEqual(loaded.raw,new Uint8Array(raw(entry)));assert.equal(loaded.trace.identity,nominal.identity);
  const broken=async url=>new URL(url).pathname.endsWith('catalogue.json')?new Response('{}'):fetcher(url);await assert.rejects(loadCatalogue(base,broken),/checksum/);
  await assert.rejects(loadRecording(entry,catalogue,{base,fetcher:async()=>new Response(new Uint8Array(entry.bytes))}),/checksum/);
  const bad=structuredClone(catalogue);bad.entries[0].file='../escape.json.gz';assert.throws(()=>validateCatalogue(bad),/path/);
  const dup=structuredClone(catalogue);dup.entries[0]=dup.entries[1];assert.throws(()=>validateCatalogue(dup),/identity/);
  await assert.rejects(loadCatalogue(base,async()=>new Response('',{status:404})),/unavailable/);
  const cancelled=new AbortController();cancelled.abort();let fetched=false;
  await assert.rejects(loadRecording(entry,catalogue,{base,signal:cancelled.signal,fetcher:async()=>{fetched=true;return new Response(raw(entry));}}));assert.equal(fetched,false);
});
test('bounded decompression rejects a gzip bomb even with matching compressed bytes',async()=>{
  const bomb=gzipSync(Buffer.alloc(16*1024*1024+1)),c=structuredClone(catalogue),e=c.entries[0];e.bytes=bomb.length;e.sha256=await digest(bomb);
  await assert.rejects(loadRecording(e,c,{base,fetcher:async()=>new Response(bomb)}),/byte limit/);
});
test('corrupt clock, command, forecast acceptance, received errors and provenance are refused',()=>{
  const changes=[v=>v.frames[1].state[0]++,v=>v.frames[0].action[0]=2,v=>v.frames[0].forecast.accepted=false,v=>v.frames[0].forecast.measured_error.speed_m_s=0,v=>v.frames[0].forecast.history_times_s.push(.1),v=>v.frames[0].forecast.privileged_inputs=true,v=>v.frames.at(-2).forecast.measured_error={...v.frames[0].forecast.measured_error},v=>v.in_process_verification_only=false,v=>v.frames[0].observation.proprio[12]=.5,v=>v.frames[0].phase=9,v=>v.frames[0].supervision.override=1,v=>v.outcome.done=false];
  for(const change of changes){const v=structuredClone(nominal);change(v);assert.throws(()=>validateTrace(v,entry,catalogue));}
});
test('the isolated view binds its controls, labels recorded sources and keeps dependencies local',()=>{
  const html=readFileSync(new URL('index.html',root),'utf8'),js=readFileSync(new URL('viewer.js',root),'utf8');
  assert.match(html,/<span>Recorded synthetic playback<\/span>/);assert.match(html,/No live inference/);assert.match(html,/Download recording/);assert.match(html,/Recorded decision/);
  assert.doesNotMatch(js,/\/api\/|SimulationClient/);assert.match(js,/document\.hidden/);assert.match(js,/prefers-reduced-motion/);
  assert.match(js,/new Blob\(\[raw\]/);assert.match(js,/selection\.download\(\)/);assert.match(html,/<base href="\.\.\/\.\.\/\.\.\/">/);
  const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length);
  for(const [,id] of js.matchAll(/\$\('([^']+)'\)/g))assert.ok(ids.includes(id),`Missing binding ${id}`);
  for(const prefix of ['proposal','applied'])for(let i=0;i<4;i++)assert.ok(ids.includes(`${prefix}-${i}`));
  const repo=new URL('../../../',root),map=JSON.parse(html.match(/<script type="importmap">(.*?)<\/script>/s)[1]).imports,seen=new Set();
  function visit(url){if(seen.has(url.href))return;seen.add(url.href);assert.equal(url.protocol,'file:');const code=readFileSync(url,'utf8');
    if(url.pathname.endsWith('.css'))for(const [,path] of code.matchAll(/url\(['"]?([^)'"\s]+)['"]?\)/g)){const next=new URL(path,url);assert.ok(readFileSync(next).length);if(next.pathname.endsWith('.css'))visit(next);}
    else for(const [,path] of code.replace(/\/\*[\s\S]*?\*\//g,'').matchAll(/^\s*(?:import|export)\s+[^;]*?\bfrom\s*['"]([^'"]+)['"]/gm)){assert.ok(path.startsWith('.')||map[path],`Unmapped dependency ${path}`);visit(path.startsWith('.')?new URL(path,url):new URL(map[path],repo));}
  }
  visit(new URL('viewer.js',root));visit(new URL('viewer.css',root));
  for(const [,path] of html.matchAll(/(?:href|src)="([^"]+)"/g))if(path!=='../../../')assert.ok(readFileSync(new URL(path.endsWith('/')?path+'index.html':path,repo)).length,`Missing linked asset ${path}`);
  const config=JSON.parse(readFileSync(new URL('data/experience.json',repo)));for(const key of ['ore','floor','loader'])assert.ok(readFileSync(new URL(config.assets[key],repo)).length);
});
