import {present} from '../qualified-sensor-demo/presentation.mjs';
export function recordedPresent(run,frame){const result=present(run,frame);return {...result,forecastStatus:!frame.forecast?(run.forecasts_enabled?'No forecast had been issued before this recorded decision.':'Forecast computation was disabled in this recording.'):result.forecastStatus.replace('control continues','recorded control continued').replace('Forecast computation is off for this run.','Forecast computation was disabled in this recording.').replace('waiting for the next sensor reading','no comparable next reading was recorded')};}
export function controllerDescription(source){return source==='reference'?'Recorded controller: conventional feedback and planning. The table compares the recorded task proposal and applied commands.':'Recorded controller: fitted feedback with conventional planning and guards. The table compares the recorded task proposal and applied commands.';}
export function eventsFor(trace){
  const events=[{kind:'initial',index:0,label:'Initial state'}],seen=new Set(['initial']);
  const add=(kind,index,label)=>{if(!seen.has(kind)){seen.add(kind);events.push({kind,index,label});}};
  for(let i=0;i<trace.frames.length-1;i++){const row=trace.frames[i],f=row.forecast,index=i+1;
    if(row.transfer.loaded_kg>1e-8)add('pickup',index,'First material pickup');
    if(row.transfer.delivered_kg>1e-8)add('delivery',index,'First material delivery');
    if(row.supervision.override)add('guard',index,'First guard takeover');
    if(i&&trace.frames[i-1].supervision.override&&!row.supervision.override)add('recovery',index,'Guard recovery');
    if(f.enabled&&f.refusal_reason)add('withheld',index,'First withheld forecast');
    if(f.accepted&&f.measured_error?.within_recorded_error_limits===false)add('miss',index,'First accepted forecast miss');
    if(f.comparison_scope==='partial_interval_outside_sensor_horizon')add('partial',index,'Short terminal comparison');
  }
  const criterion=trace.scenario_evaluation.criterion;add('final',trace.frames.length-1,criterion==='delivery'?'Recorded delivery outcome':criterion==='accepted_refusal'?'Recorded no-progress hold outcome':'Recorded stop outcome');
  return events.sort((a,b)=>a.index-b.index);
}
export function summaryFor(entry){const c=entry.counts;return {available:`${c.available} / ${c.decisions} recorded decisions`,accepted:`${c.accepted} / ${c.available} available forecasts`,compared:`${c.accepted_measured} accepted complete comparisons`,highErrors:c.accepted_measured?`${c.accepted_measured_high_error} / ${c.accepted_measured} accepted complete comparisons`:'No accepted complete comparisons',shortened:`${c.partial_withheld} available comparisons withheld`,note:'Counts describe this saved recording. Acceptance is an input filter, not measured accuracy.'};}
export function historyFor(trace,index){
  if(index===0)return [];const decision=index-1,result=[];
  for(let i=decision;i>=Math.max(0,decision-5);i--){const row=trace.frames[i],p=row.observation.proprio,age=p[13]-(p[13]-p[11]),mask=row.observation.range_valid.flat().map(v=>age<=.2?v:0);
    result.push({decision:i,time_s:p[13],speed_m_s:p[4],carried_kg:p[8],range_age_s:age,valid_cells:mask.reduce((a,b)=>a+b,0),action:row.action.slice()});
  }return result;
}
export function rangeFor(trace,index){
  const forecast=index?trace.frames[index-1].forecast:null;if(!forecast?.available)return {available:false,reason:'No available recorded forecast.',cells:[]};
  if(forecast.comparison_scope!=='next_received_numeric_observation')return {available:false,reason:'No complete 0.1 s received comparison.',cells:[]};
  const target=trace.frames[index].observation,p=target.proprio,age=p[13]-(p[13]-p[11]),cells=[];
  for(let row=0;row<5;row++)for(let col=0;col<5;col++){const valid=age<=.2&&target.range_valid[row][col]===1,predicted_m=forecast.observation.local_height_m[row][col],received_m=valid?target.local_height_m[row][col]:null;cells.push({row,col,valid,predicted_m,received_m,absolute_error_m:valid?Math.abs(predicted_m-received_m):null});}
  return {available:true,accepted:forecast.accepted,cells,reason:forecast.accepted?'Accepted recorded forecast. Missing target cells stay missing.':'Recorded forecast was not accepted by the input gate.'};
}
