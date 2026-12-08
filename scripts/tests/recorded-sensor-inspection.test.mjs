import test from 'node:test';import assert from 'node:assert/strict';
import {recordedPresent,controllerDescription} from '../../docs/phase-11/recorded-sensor-demo/inspection.mjs';
const run={forecasts_enabled:true,telemetry:{status:'ready',sensor:{fresh:true,age_s:0,valid_cells:25}},playback:{finished:false}};
test('recorded frame zero and disabled computation never suggest new inference',()=>{assert.match(recordedPresent(run,{t_s:0,forecast:null}).forecastStatus,/had been issued/);assert.match(recordedPresent({...run,forecasts_enabled:false},{t_s:0,forecast:null}).forecastStatus,/was disabled/);});
test('command descriptions distinguish reference and fitted control',()=>{assert.match(controllerDescription('reference'),/conventional feedback/);assert.doesNotMatch(controllerDescription('reference'),/fitted/);assert.match(controllerDescription('learned_linear'),/fitted feedback/);});
import {readFileSync} from 'node:fs';import {gunzipSync} from 'node:zlib';
import {eventsFor} from '../../docs/phase-11/recorded-sensor-demo/inspection.mjs';
const root=new URL('../../docs/phase-11/recorded-sensor-demo/',import.meta.url),catalogue=JSON.parse(readFileSync(new URL('catalogue.json',root)));
test('inspection moments are exact recorded facts across all forty cases',()=>{
 for(const entry of catalogue.entries){const trace=JSON.parse(gunzipSync(readFileSync(new URL(entry.file,root)))),before=JSON.stringify(trace),events=eventsFor(trace);assert.equal(events[0].index,0);assert.equal(events.at(-1).index,trace.frames.length-1);assert.equal(new Set(events.map(e=>e.kind)).size,events.length);
  for(const event of events){assert.ok(event.index>=0&&event.index<trace.frames.length);if(event.kind==='initial'||event.kind==='final')continue;const row=trace.frames[event.index-1];if(event.kind==='pickup')assert.ok(row.transfer.loaded_kg>1e-8);if(event.kind==='delivery')assert.ok(row.transfer.delivered_kg>1e-8);if(event.kind==='miss')assert.equal(row.forecast.measured_error.within_recorded_error_limits,false);if(event.kind==='guard')assert.equal(row.supervision.override,true);if(event.kind==='partial')assert.equal(row.forecast.measured_error,null);}
  assert.equal(JSON.stringify(trace),before);if(!entry.forecasts_enabled)assert.ok(!events.some(e=>['withheld','miss','partial'].includes(e.kind)));
 }
});
import {summaryFor} from '../../docs/phase-11/recorded-sensor-demo/inspection.mjs';
test('recording summaries retain denominators and do not turn empty comparisons into success',()=>{for(const entry of catalogue.entries){const summary=summaryFor(entry);assert.ok(summary.available.startsWith(`${entry.counts.available} / ${entry.counts.decisions}`));assert.ok(!JSON.stringify(summary).includes('NaN'));if(!entry.counts.accepted_measured)assert.equal(summary.highErrors,'No accepted complete comparisons');else assert.ok(summary.highErrors.startsWith(`${entry.counts.accepted_measured_high_error} / ${entry.counts.accepted_measured}`));}});
