import {present as controlPresent,command} from '../harvest-demo/presentation.mjs';
export {command};
export const SOURCE='noise_balanced_causal_stability_load_mixture';
const metric=(value,scale,unit)=>Number.isFinite(value)?`${(value*scale).toFixed(2)} ${unit}`:'Not measured';
const reasons={disabled:'Forecast computation is off for this run.',range_unavailable:'Range unavailable; forecast withheld.',outside_recorded_scope:'Outside recorded forecast scope; control continues.',invalid_input:'Invalid sensor input; forecast withheld.',model_error:'Forecast model unavailable; control continues.',invalid_output:'Invalid model output; forecast withheld.',score_above_threshold:'Forecast withheld by the recorded score gate.'};

export function ghostForecast(f,show=true){
  if(!show||!f||f.source!==SOURCE||!f.enabled||!f.available||!f.accepted||!f.input_usable||!f.context_supported||!f.model_gate_passed||f.influences_action||f.privileged_inputs)return null;
  if(f.comparison_scope!=='next_received_numeric_observation'||!f.measured_error||!Number.isFinite(f.actual_interval_s)||Math.abs(f.actual_interval_s-.1)>1e-7)return null;
  const load=f.observation?.proprio?.[8];
  if(!Array.isArray(f.render_pose)||f.render_pose.length!==7||!f.render_pose.every(Number.isFinite)||!Number.isFinite(load)||load<0||load>3500)return null;
  return {pose:f.render_pose,load};
}

export function present(run,frame){
  const control=controlPresent(run,{...frame,forecast:null}),f=frame.forecast;
  const valid=!!f&&f.source===SOURCE&&f.model_gate_passed&&!f.influences_action&&!f.privileged_inputs;
  const complete=valid&&f.available&&f.comparison_scope==='next_received_numeric_observation'&&Number.isFinite(f.actual_interval_s)&&Math.abs(f.actual_interval_s-.1)<=1e-7;
  const e=complete?f.measured_error:null;
  let status=!f?(run.forecasts_enabled===false?reasons.disabled:'One decision produces a 0.1 s forecast when in scope.'):'Forecast source unavailable.';
  if(valid){
    if(!f.available||!f.accepted)status=reasons[f.refusal_reason]||'Forecast unavailable.';
    else if(f.comparison_scope==='partial_interval_outside_sensor_horizon')status='Forecast issued; terminal interval is too short to compare.';
    else if(f.comparison_scope==='invalid_target')status='Forecast issued; the next sensor reading cannot be compared.';
    else if(e)status=e.within_recorded_error_limits?'Accepted by the input gate; compared with next received sensors.':'Accepted by the input gate; measured error exceeds recorded limits.';
    else status='Forecast issued; waiting for the next sensor reading.';
  }
  return {...control,forecastStatus:status,forecastMiss:!!e&&!e.within_recorded_error_limits,
    positionError:metric(e?.position_m,1000,'mm'),speedError:metric(e?.speed_m_s,1,'m/s'),loadError:metric(e?.carried_kg,1,'kg'),
    heightError:e&&e.target_valid_cells===0?'No valid next range':metric(e?.valid_height_mae_m,1000,'mm'),
    forecastScore:valid&&Number.isFinite(f.disagreement)&&Number.isFinite(f.threshold)?`${f.disagreement.toFixed(3)} / ${f.threshold.toFixed(3)}`:'Not evaluated',
    forecastHistory:valid?`${f.history_samples} of 6 samples`:'Not sampled',
    forecastTime:valid&&Number.isFinite(f.produced_at_s)?`Forecast input ${f.produced_at_s.toFixed(1)} s. Nominal horizon 0.1 s.`:'No forecast input yet.'};
}
