import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {readLink,linkFor} from '../../docs/phase-11/recorded-sensor-demo/links.mjs';
const base='https://example.test/docs/phase-11/recorded-sensor-demo/';
const catalogue=JSON.parse(readFileSync(new URL('../../docs/phase-11/recorded-sensor-demo/catalogue.json',import.meta.url)));

test('default links retain the paused nominal recording and existing display settings',()=>{
  const state=readLink(base,catalogue);assert.equal(state.entry.id,'00-on');assert.equal(state.decision,0);assert.equal(state.pace,1);assert.equal(state.showForecast,true);
  assert.equal('autoplay' in state,false);assert.equal(readLink(base+'?autoplay=true',catalogue).decision,0);
});
test('all forty recording bounds and display settings round trip without frame clamping',()=>{
  for(const entry of catalogue.entries)for(const index of [0,Math.floor(entry.frames/2),entry.frames-1])for(const pace of [.5,1,2,4])for(const showForecast of [true,false]){
    const expected={entry,decision:index,pace,showForecast},href=linkFor(base,expected);assert.deepEqual(readLink(href,catalogue),expected);
  }
  for(const entry of catalogue.entries)assert.throws(()=>readLink(base+`?recording=${entry.id}&decision=${entry.frames}`,catalogue),/outside/);
});
test('links preserve the viewer path and remove credentials and unrelated query/fragment data',()=>{
  const state=readLink(base,catalogue),href=linkFor('https://name:secret@example.test/demo/index.html?token=private#old',state),url=new URL(href);
  assert.equal(url.pathname,'/demo/index.html');assert.equal(url.username,'');assert.equal(url.password,'');assert.equal(url.hash,'');
  assert.deepEqual([...url.searchParams.keys()],['recording','decision','pace','forecast']);assert.equal(url.searchParams.has('token'),false);
  assert.equal(readLink(base+'?unrelated=ignored&decision=1',catalogue).decision,1);
});
test('ambiguous, malformed and external-path selectors are refused',()=>{
  const invalid=['recording=00-on&recording=00-off','decision=1&decision=2','pace=1&pace=2','forecast=show&forecast=hide',
    'recording=../traces/00-on.json.gz','recording=https://example.test/trace','recording=99-on','decision=-1','decision=1.5','decision=1e2','decision=01','decision=Infinity','decision=','pace=3','pace=NaN','forecast=true'];
  for(const query of invalid)assert.throws(()=>readLink(base+'?'+query,catalogue),/Invalid recording link/);
  const state=readLink(base,catalogue);assert.throws(()=>linkFor('file:///demo/index.html',state),/static-server/);
  assert.throws(()=>linkFor(base,{...state,decision:NaN}),/outside/);assert.throws(()=>linkFor(base,{...state,showForecast:1}),/visibility/);
});
