import test from 'node:test';import assert from 'node:assert/strict';
import {recordedPresent,controllerDescription} from '../../docs/phase-11/recorded-sensor-demo/inspection.mjs';
const run={forecasts_enabled:true,telemetry:{status:'ready',sensor:{fresh:true,age_s:0,valid_cells:25}},playback:{finished:false}};
test('recorded frame zero and disabled computation never suggest new inference',()=>{assert.match(recordedPresent(run,{t_s:0,forecast:null}).forecastStatus,/had been issued/);assert.match(recordedPresent({...run,forecasts_enabled:false},{t_s:0,forecast:null}).forecastStatus,/was disabled/);});
test('command descriptions distinguish reference and fitted control',()=>{assert.match(controllerDescription('reference'),/conventional feedback/);assert.doesNotMatch(controllerDescription('reference'),/fitted/);assert.match(controllerDescription('learned_linear'),/fitted feedback/);});
