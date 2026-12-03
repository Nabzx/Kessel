import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {SOURCE,ghostForecast,present} from '../../docs/phase-11/qualified-sensor-demo/presentation.mjs';

const run={forecasts_enabled:true,telemetry:{status:'ready',sensor:{fresh:true,age_s:0,valid_cells:25}},playback:{finished:false}};
const forecast={source:SOURCE,enabled:true,available:true,accepted:true,input_usable:true,context_supported:true,model_gate_passed:true,
  influences_action:false,privileged_inputs:false,comparison_scope:'next_received_numeric_observation',actual_interval_s:.1,
  render_pose:[0,0,0,0,0,0,0],observation:{proprio:Array(15).fill(0)},disagreement:.25,threshold:.508733245991731,
  history_samples:6,produced_at_s:1,measured_error:{position_m:.001,speed_m_s:.02,carried_kg:3,valid_height_mae_m:.004,target_valid_cells:25,within_recorded_error_limits:true}};
const render=f=>present(run,{t_s:1.1,forecast:f});

test('only an accepted in-scope complete sensor forecast supplies a ghost',()=>{
  assert.deepEqual(ghostForecast(forecast),{pose:forecast.render_pose,load:0});
  assert.equal(ghostForecast(forecast,false),null);
  for(const changes of [{source:'privileged_hybrid_shadow'},{enabled:false},{available:false},{accepted:false},{input_usable:false},{context_supported:false},
    {model_gate_passed:false},{influences_action:true},{privileged_inputs:true},{actual_interval_s:.03},{comparison_scope:'invalid_target'},
    {measured_error:null},{render_pose:[NaN,0,0,0,0,0,0]},{observation:{proprio:Array(15).fill(4000)}}])assert.equal(ghostForecast({...forecast,...changes}),null);
});

test('issued acceptance cannot conceal a measured miss',()=>{
  const miss={...forecast,measured_error:{...forecast.measured_error,carried_kg:75,within_recorded_error_limits:false}};
  assert.ok(ghostForecast(miss));
  assert.match(render(miss).forecastStatus,/measured error exceeds recorded limits/);
  assert.equal(render(miss).forecastMiss,true);assert.equal(render(miss).loadError,'75.00 kg');
  assert.equal(render(forecast).forecastScore,'0.250 / 0.509');
  assert.equal(render(forecast).positionError,'1.00 mm');assert.equal(render(forecast).heightError,'4.00 mm');
});

test('disabled, failed and unsupported forecasts retain specific refusals',()=>{
  const expected={disabled:/computation is off/,range_unavailable:/Range unavailable/,outside_recorded_scope:/Outside recorded forecast scope/,
    invalid_input:/Invalid sensor input/,model_error:/model unavailable/,invalid_output:/Invalid model output/,score_above_threshold:/recorded score gate/};
  for(const [refusal_reason,message] of Object.entries(expected)){
    const f={...forecast,available:false,accepted:false,refusal_reason,measured_error:null};
    assert.match(render(f).forecastStatus,message);assert.equal(render(f).loadError,'Not measured');assert.equal(ghostForecast(f),null);
  }
  assert.match(present({...run,forecasts_enabled:false},{t_s:0,forecast:null}).forecastStatus,/computation is off/);
});

test('partial intervals, invalid targets and missing range cannot claim an error',()=>{
  for(const comparison_scope of ['partial_interval_outside_sensor_horizon','invalid_target']){
    const f={...forecast,comparison_scope,actual_interval_s:.03};
    assert.equal(render(f).positionError,'Not measured');assert.equal(render(f).loadError,'Not measured');assert.equal(ghostForecast(f),null);
  }
  assert.match(render({...forecast,comparison_scope:'partial_interval_outside_sensor_horizon'}).forecastStatus,/too short to compare/);
  assert.equal(render({...forecast,measured_error:{...forecast.measured_error,target_valid_cells:0,valid_height_mae_m:null}}).heightError,'No valid next range');
  assert.equal(render({...forecast,measured_error:{...forecast.measured_error,position_m:NaN}}).positionError,'Not measured');
});

test('the view separates per-run inference from pose visibility and checks service admission',()=>{
  const root=new URL('../../docs/phase-11/qualified-sensor-demo/',import.meta.url);
  const html=readFileSync(new URL('index.html',root),'utf8'),js=readFileSync(new URL('viewer.js',root),'utf8');
  assert.match(html,/<input id="forecasts-enabled" type="checkbox" checked>/);assert.match(html,/<input id="show-forecast" type="checkbox" checked>/);
  assert.match(html,/Forecasts never choose actions/);assert.match(html,/measured errors can still exceed/);
  assert.match(js,/forecasts_enabled:\$\('forecasts-enabled'\)\.checked/);
  assert.match(js,/info\.forecast_source!==SOURCE/);assert.match(js,/!info\.sensor_runtime_receipt_sha256/);assert.match(js,/info\.in_process_verification_only/);
  assert.match(js,/client\.exportTrace\(\)/);assert.doesNotMatch(html,/failed gate|Experimental sensor/);
  const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length);
  for(const [,id] of js.matchAll(/\$\('([^']+)'\)/g))assert.ok(ids.includes(id),`Missing DOM binding: ${id}`);
  for(const [,path] of js.matchAll(/from '([^']+)'/g))if(path.startsWith('.'))assert.ok(readFileSync(new URL(path,root)).length);
});
