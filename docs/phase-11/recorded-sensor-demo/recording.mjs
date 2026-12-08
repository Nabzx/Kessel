import {readAsset,readStream} from './reads.mjs';
import {SOURCE} from '../qualified-sensor-demo/presentation.mjs';
const BASE=new URL('./',import.meta.url),LIMIT=16*1024*1024;
const need=(v,message)=>{if(!v)throw Error(message);};
const hash=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const vec=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite);
const ordered=v=>Array.isArray(v)?v.map(ordered):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,ordered(v[k])])):v;
const same=(a,b)=>JSON.stringify(ordered(a))===JSON.stringify(ordered(b));
const close=(a,b)=>Number.isFinite(a)&&Math.abs(a-b)<=1e-9+1e-8*Math.abs(b);
const finite=v=>{if(typeof v==='number')need(Number.isFinite(v),'Nonfinite recording value');else if(v&&typeof v==='object')Object.values(v).forEach(finite);};
export const digest=async bytes=>{need(globalThis.crypto?.subtle,'Recorded playback requires HTTPS or localhost for integrity checks.');return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');};

const bounded=readStream;
const read=(url,fetcher,limit,signal)=>readAsset(url,{fetcher,limit,signal});

const object=v=>!!v&&typeof v==='object'&&!Array.isArray(v);
const countKeys=['decisions','available','accepted','partial_withheld','measured','measured_high_error','accepted_measured','accepted_measured_high_error'];
export function validateCounts(v,decisions){
  need(object(v)&&Object.keys(v).length===countKeys.length&&countKeys.every(k=>Number.isSafeInteger(v[k])&&v[k]>=0),'Invalid recording counts');
  need(v.decisions===decisions&&v.available<=decisions&&v.accepted<=v.available&&v.measured+v.partial_withheld===v.available&&v.measured_high_error<=v.measured&&v.accepted_measured<=Math.min(v.accepted,v.measured)&&v.accepted-v.accepted_measured<=v.partial_withheld&&v.accepted_measured_high_error<=v.accepted_measured,'Contradictory recording counts');return v;
}
export function validateManifest(m){
  need(object(m)&&m.kind==='recorded_sensor_demo_manifest_v1'&&m.traces===40&&Number.isSafeInteger(m.data_bytes)&&m.data_bytes>0&&m.data_bytes<=8*1024*1024,'Recorded manifest differs');
  need(['source_archive_sha256','protocol_sha256','preparer_sha256','reviewer_sha256','runtime_receipt_sha256'].every(k=>hash(m[k]))&&['new_physical_decisions','model_inference_calls','training_updates','browsers_started','sockets_bound'].every(k=>m[k]===0),'Recorded manifest provenance differs');
  const paths=['catalogue.json'];for(let i=0;i<20;i++)for(const arm of ['off','on'])paths.push(`traces/${String(i).padStart(2,'0')}-${arm}.json.gz`);
  need(object(m.files)&&Object.keys(m.files).length===paths.length&&paths.every(p=>hash(m.files[p])),'Recorded manifest paths differ');return m;
}

export function validateCatalogue(c){
  need(c?.schema==='kessel.recorded-sensor-demo-1'&&c.source_kind==='recorded_synthetic'&&c.live_inference===false&&c.field_validation===false&&c.forecast_source===SOURCE,'Recorded source differs');
  need(hash(c.runtime_sha256)&&hash(c.runtime_receipt_sha256)&&hash(c.sensor_study_sha256)&&hash(c.control_qualification_sha256)&&hash(c.feedback_sha256),'Missing recorded receipt identity');
  need(c.scope?.controller==='learned_linear'&&same(c.scope.patterns,[null])&&c.scope.initial_feasibility_required===true&&Array.isArray(c.scope.families)&&c.scope.families.length===12&&c.scope.families.every(v=>typeof v==='string')&&new Set(c.scope.families).size===12,'Recorded scope differs');
  need(Number.isFinite(c.threshold)&&c.threshold>=0&&Object.keys(c.checkpoints||{}).length===3&&['checkpoint_sha256','temporal_checkpoint_sha256','base_checkpoint_sha256'].every(k=>hash(c.checkpoints[k])),'Recorded checkpoint/threshold differs');
  need(Array.isArray(c.entries)&&c.entries.length===40,'Forty recorded traces required');const ids=new Set();
  for(const e of c.entries){
    need(object(e)&&typeof e.id==='string'&&/^\d{2}-(on|off)$/.test(e.id)&&e.pair===e.id.slice(0,2)&&e.file===`traces/${e.id}.json.gz`&&!ids.has(e.id),'Invalid recorded trace path or identity');ids.add(e.id);
    need(e.forecasts_enabled===e.id.endsWith('-on')&&hash(e.sha256)&&Number.isInteger(e.bytes)&&e.bytes>0&&e.bytes<=LIMIT&&Number.isInteger(e.frames)&&e.frames>=1&&e.frames<=1001&&Number.isFinite(e.duration_s)&&e.duration_s>=0,'Invalid recording bounds');
    need(object(e.case)&&['reference','learned_linear'].includes(e.case.source)&&[...c.scope.families,'range_dropout','prepared_no_progress'].includes(e.case.family)&&Number.isSafeInteger(e.case.seed)&&e.case.seed>=0&&(e.case.pattern===null||['recovery','carry_loss','stale_clearance','old_clearance','missing_clearance'].includes(e.case.pattern)&&e.case.family==='nominal'),'Missing recording metadata');
    validateCounts(e.counts,e.frames-1);
    need(object(e.outcome)&&['delivery','stop','accepted_refusal'].includes(e.outcome.criterion)&&typeof e.outcome.passed_as_recorded==='boolean'&&typeof e.outcome.full_success==='boolean'&&Number.isFinite(e.outcome.delivered_kg)&&e.outcome.delivered_kg>=0&&typeof e.outcome.reason==='string','Invalid recorded outcome');
    need(e.frames===1?e.duration_s===0:e.duration_s>(e.frames-2)*.1-1e-7&&e.duration_s<=(e.frames-1)*.1+1e-7,'Recorded duration outside decision bounds');
  }
  for(let i=0;i<20;i++){
    const pair=String(i).padStart(2,'0'),a=c.entries.find(e=>e.id===pair+'-off'),b=c.entries.find(e=>e.id===pair+'-on');
    need(a&&b&&same(a.case,b.case)&&a.frames===b.frames&&a.duration_s===b.duration_s&&same(a.outcome,b.outcome),'Matched recording pair differs');
  }
  return c;
}

export async function loadCatalogue(base=BASE,fetcher=fetch,{signal}={}){
  const manifest=JSON.parse(new TextDecoder().decode(await read(new URL('manifest.json',base),fetcher,1024*1024,signal)));
  validateManifest(manifest);
  const raw=await read(new URL('catalogue.json',base),fetcher,1024*1024,signal);need(await digest(raw)===manifest.files['catalogue.json'],'Recording catalogue checksum differs');
  const catalogue=validateCatalogue(JSON.parse(new TextDecoder().decode(raw)));
  need(catalogue.runtime_receipt_sha256===manifest.runtime_receipt_sha256&&catalogue.entries.every(e=>manifest.files[e.file]===e.sha256)&&catalogue.entries.reduce((n,e)=>n+e.bytes,raw.length)===manifest.data_bytes,'Recorded manifest references differ');return catalogue;
}

function observation(o,predicted=false){
  const key=predicted?'range_valid_probability':'range_valid';need(o&&Object.keys(o).length===3&&vec(o.proprio,15),'Invalid recorded observation');const p=o.proprio.slice();
  for(const name of ['local_height_m',key]){need(Array.isArray(o[name])&&o[name].length===5&&o[name].every(v=>vec(v,5)),'Invalid local sensor grid');p.push(...o[name].flat());}
  need(p.slice(15,40).every(v=>v>=0)&&p.slice(40).every(v=>predicted?v>=0&&v<=1:v===0||v===1),'Invalid height or range mask');
  need(p[11]>=0&&p[12]>=0&&p[12]<=1&&p[14]>=0&&p[14]<=1&&Math.abs(Math.hypot(p[2],p[3])-1)<=1e-5,'Invalid sensor bounds');
  if(predicted)need(p[4]>=-1.5&&p[4]<=2&&p[8]>=0&&p[8]<=3500,'Forecast outside recorded bounds');
  else{need(p[12]===0||p[12]===1,'Nonboolean recorded freshness');const age=p[13]-(p[13]-p[11]),mask=p.slice(40).map(v=>age<=.2?v:0);p[11]=age;p[12]=Number(age<=.2&&mask.some(Boolean));for(let i=0;i<25;i++){p[15+i]*=mask[i];p[40+i]=mask[i];}}
  return p;
}
function errors(q,y){const mask=y.slice(40),n=mask.reduce((a,b)=>a+b,0),position=Math.hypot(q[0]-y[0],q[1]-y[1]),speed=Math.abs(q[4]-y[4]),load=Math.abs(q[8]-y[8]),height=n?mask.reduce((s,m,i)=>s+Math.abs(q[15+i]-y[15+i])*m,0)/n:null;return {position_m:position,speed_m_s:speed,carried_kg:load,valid_height_mae_m:height,target_valid_cells:n,validity_brier:mask.reduce((s,m,i)=>s+(q[40+i]-m)**2,0)/25,freshness_brier:(q[12]-y[12])**2,within_recorded_error_limits:position<=.05&&speed<=.05&&load<=50&&(height===null||height<=.05)};}

export function validateTrace(v,e,c){
  finite(v);need(v?.export_kind==='executed_qualified_sensor_shadow_trace'&&v.mode==='live_synthetic'&&v.applied_machine_commands===false&&v.forecast_influences_action===false,'Invalid recorded trace source');
  need(v.forecast_source===SOURCE&&v.sensor_model_gate_passed===true&&v.forecast_qualification==='passed_recorded_scope'&&v.in_process_verification_only===true&&v.sensor_runtime_receipt_sha256===null,'Recorded regression scope differs');
  need(v.runtime_sha256===c.runtime_sha256&&v.sensor_study_sha256===c.sensor_study_sha256&&same(v.forecast_model_checkpoints,c.checkpoints)&&same(v.sensor_model_scope,c.scope)&&v.forecast_checkpoint_sha256===c.checkpoints.checkpoint_sha256,'Recorded model references differ');
  need(v.control_qualification_sha256===c.control_qualification_sha256&&v.checkpoint_sha256===(v.source==='learned_linear'?c.feedback_sha256:null),'Recorded control references differ');
  need(v.family===e.case.family&&v.source===e.case.source&&v.pattern===e.case.pattern&&v.scenario?.seed===e.case.seed&&v.scenario.family===v.family&&v.forecasts_enabled===e.forecasts_enabled,'Selected recording identity differs');
  const frames=v.frames,n=e.frames-1;need(Array.isArray(frames)&&frames.length===e.frames&&v.outcome?.decisions===n&&close(frames.at(-1).t_s,e.duration_s),'Recorded frame count/duration differs');
  need(v.initial_admission?.controller_input===false&&typeof v.initial_admission.supported==='boolean','Missing synthetic initial admission');
  const context=v.source==='learned_linear'&&v.pattern===null&&c.scope.families.includes(v.family)&&v.initial_admission.supported;
  const counts={decisions:n,available:0,accepted:0,partial_withheld:0,measured:0,measured_high_error:0,accepted_measured:0,accepted_measured_high_error:0};let calls=0;
  const observed=frames.map(f=>observation(f.observation));
  frames.forEach((frame,i)=>{
    const s=frame.state;need(vec(s,102)&&vec(frame.wheel_angles_rad,4)&&frame.step_index===i&&Number.isInteger(frame.phase)&&frame.phase>=0&&frame.phase<=4&&close(frame.t_s,s[10])&&close(frame.t_s,observed[i][13]),'Invalid recorded state or clock');
    need(s.slice(7,10).concat(s.slice(15,79)).every(v=>v>=0)&&s[81]>0&&close(s.slice(15,79).reduce((a,b)=>a+b,0)*.25*s[81]+s[7]+s[8]+s[9],s[82]),'Recorded material ledger differs');
    if(i)need(same(frames[i-1].next_state,s)&&same(frames[i-1].next_observation,frame.observation)&&frame.t_s>frames[i-1].t_s&&frame.t_s-frames[i-1].t_s<=.1+1e-7&&same(frame.last_action,frames[i-1].action),'Recorded continuity differs');
    else need(frame.t_s===0&&frame.last_action===null,'Recorded initial frame differs');
    if(i===n){need(same(frame.forecast,n?frames[i-1].forecast:null),'Final recorded forecast differs');return;}
    need(vec(frame.action,4)&&frame.action.every(a=>Math.abs(a)<=1)&&same(frame.action,frame.supervision?.applied_action)&&typeof frame.supervision.override==='boolean'&&typeof frame.supervision.proposal_source==='string'&&Number.isFinite(frame.reward),'Recorded command differs');
    const next=frame.next_state,transfer=frame.transfer;need(vec(next,102)&&['loaded_kg','delivered_kg','spilled_kg'].every(k=>Number.isFinite(transfer?.[k])&&transfer[k]>=-1e-8)&&close(next[8]-s[8],transfer.delivered_kg)&&close(next[9]-s[9],transfer.spilled_kg)&&close(next[7]-s[7],transfer.loaded_kg-transfer.delivered_kg-transfer.spilled_kg),'Recorded transfer differs');
    const f=frame.forecast,x=observed[i],y=observed[i+1],usable=x[12]===1&&x[11]<=.2+1e-9&&x.slice(40).reduce((a,b)=>a+b,0)>=5;
    need(f?.source===SOURCE&&f.model_gate_passed===true&&f.privileged_inputs===false&&f.influences_action===false&&f.enabled===v.forecasts_enabled&&typeof f.available==='boolean'&&typeof f.accepted==='boolean','Recorded forecast provenance differs');
    need(f.for_decision===i&&close(f.produced_at_s,x[13])&&close(f.nominal_horizon_s,.1)&&f.threshold===c.threshold&&f.input_usable===usable&&f.context_supported===context,'Recorded forecast scope differs');
    const history=frames.slice(Math.max(0,i-5),i+1).reverse().map(row=>row.observation.proprio[13]);need(same(f.history_times_s,history)&&f.history_samples===history.length&&f.history_reset===null,'Recorded causal history differs');
    const eligible=v.forecasts_enabled&&usable&&context,reason=!v.forecasts_enabled?'disabled':!usable?'range_unavailable':!context?'outside_recorded_scope':null;calls+=Number(eligible);
    need(reason===null||!f.available&&f.refusal_reason===reason,'Recorded refusal differs');
    const interval=y[13]-x[13];need(close(f.actual_interval_s,interval),'Recorded comparison interval differs');
    if(!f.available){need(!f.accepted&&['observation','render_pose','disagreement','original_model_error_scores','measured_error'].every(k=>f[k]===null)&&f.comparison_scope==='forecast_unavailable'&&(reason!==null||['model_error','invalid_output'].includes(f.refusal_reason)),'Invalid unavailable forecast');return;}
    need(eligible&&Number.isFinite(f.disagreement)&&f.disagreement>=0&&f.accepted===(f.disagreement<=c.threshold)&&f.refusal_reason===(f.accepted?null:'score_above_threshold'),'Recorded acceptance differs');
    need(vec(f.original_model_error_scores,4)&&f.original_model_error_scores.every(v=>v>=0)&&Array.isArray(f.known_priors)&&f.known_priors.every(v=>typeof v==='string')&&typeof f.score_source==='string','Recorded forecast source detail differs');
    counts.available++;counts.accepted+=Number(f.accepted);const q=observation(f.observation,true),pose=[q[0],q[1],Math.atan2(q[2],q[3]),...q.slice(4,8)];need(vec(f.render_pose,7)&&pose.every((p,j)=>close(f.render_pose[j],p))&&Math.abs(q[13]-x[13]-.1)<=1e-7,'Recorded forecast pose/horizon differs');
    if(Math.abs(interval-.1)>1e-7){need(f.measured_error===null&&f.comparison_scope==='partial_interval_outside_sensor_horizon','Partial recording claims full-horizon errors');counts.partial_withheld++;return;}
    const expected=errors(q,y);need(f.comparison_scope==='next_received_numeric_observation'&&f.measured_error&&Object.keys(f.measured_error).length===Object.keys(expected).length&&Object.entries(expected).every(([k,a])=>a===null||typeof a==='boolean'?f.measured_error[k]===a:close(f.measured_error[k],a)),'Recorded received error differs');
    counts.measured++;counts.measured_high_error+=Number(!expected.within_recorded_error_limits);if(f.accepted){counts.accepted_measured++;counts.accepted_measured_high_error+=Number(!expected.within_recorded_error_limits);}
  });
  need(v.model_calls===calls&&same(counts,e.counts),'Recorded forecast counts differ');
  const outcome=e.outcome,s=frames.at(-1).state;need(v.scenario_evaluation.criterion===outcome.criterion&&v.scenario_evaluation.passed===outcome.passed_as_recorded&&v.outcome.full_success===outcome.full_success&&v.outcome.reason===outcome.reason&&close(v.outcome.delivered_kg,outcome.delivered_kg),'Recorded outcome differs');
  need(typeof v.outcome.done==='boolean'&&typeof v.outcome.collision==='boolean'&&(!v.outcome.full_success||v.outcome.done&&!v.outcome.collision&&v.outcome.delivered_kg>=2000),'Recorded success flags differ');
  need(close(v.outcome.carried_kg,s[7])&&close(v.outcome.delivered_kg,s[8])&&close(v.outcome.spilled_kg,s[9])&&close(v.outcome.cycle_s,s[10]),'Recorded final outcome differs');return v;
}

export async function loadRecording(entry,catalogue,{fetcher=fetch,base=BASE,signal}={}){
  signal?.throwIfAborted();
  need(catalogue.entries.includes(entry),'Select a catalogued recording');const raw=await read(new URL(entry.file,base),fetcher,entry.bytes,signal);
  need(raw.length===entry.bytes&&await digest(raw)===entry.sha256,'Recording checksum or byte count differs');
  signal?.throwIfAborted();
  need(typeof DecompressionStream==='function','This browser cannot decode the recorded gzip traces');
  const decoded=await bounded(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip')),LIMIT,signal);
  signal?.throwIfAborted();
  const trace=validateTrace(JSON.parse(new TextDecoder().decode(decoded)),entry,catalogue);return {trace,raw,entry};
}

export function snapshot(trace,index){
  need(Number.isInteger(index)&&index>=0&&index<trace.frames.length,'Invalid recorded decision');const target=trace.frames[index],record=index?trace.frames[index-1]:null;
  const p=(record||target).observation.proprio,control=record?.supervision,sensor={fresh:!!p[12],age_s:p[11],valid_cells:(record||target).observation.range_valid.flat().reduce((a,b)=>a+b,0)};sensor.usable=sensor.fresh&&sensor.age_s<=.2&&sensor.valid_cells>=5;
  const frame={...target,forecast:record?.forecast||null,last_action:record?.action||null};
  const run={forecasts_enabled:trace.forecasts_enabled,telemetry:{status:control?.mode||'ready',owner:control?.proposal_source||null,input_time_s:p[13],task_time_s:control?.task_time_s??p[13],sensor,override:!!control?.override,proposal:control?.task_proposal||null,applied_action:record?.action||null},
    playback:{finished:index===trace.frames.length-1},scenario_evaluation:trace.scenario_evaluation,outcome:trace.outcome};
  return {frame,run,index,record};
}

export class ReplayClock{
  constructor(trace){this.trace=trace;this.index=0;this.cursor=0;this.paused=true;this.pace=1;}
  pause(){this.paused=true;}
  play(){if(this.index===this.trace.frames.length-1)this.seek(0);this.paused=false;}
  seek(index){need(Number.isInteger(index)&&index>=0&&index<this.trace.frames.length,'Invalid recorded decision');this.pause();this.index=index;this.cursor=this.trace.frames[index].t_s;return snapshot(this.trace,this.index);}
  step(){return this.seek(Math.min(this.index+1,this.trace.frames.length-1));}
  setPace(pace){need([.5,1,2,4].includes(pace),'Invalid recording pace');this.pace=pace;}
  update(dt){need(Number.isFinite(dt)&&dt>=0,'Invalid playback interval');if(!this.paused){this.cursor=Math.min(this.cursor+dt*this.pace,this.trace.frames.at(-1).t_s);while(this.index+1<this.trace.frames.length&&this.trace.frames[this.index+1].t_s<=this.cursor+1e-9)this.index++;if(this.index===this.trace.frames.length-1)this.pause();}return snapshot(this.trace,this.index);}
}

export class RecordingSelection{
  constructor(load){this.load=load;this.value=null;this.clock=null;this.pending=false;this.generation=0;this.abort=null;}
  clear(){this.generation++;this.clock?.pause();this.abort?.abort();this.abort=null;this.value=null;this.clock=null;this.pending=false;}
  async select(entry){const generation=++this.generation;this.clock?.pause();this.abort?.abort();this.abort=new AbortController();this.value=null;this.clock=null;this.pending=true;
    try{const value=await this.load(entry,{signal:this.abort.signal});if(generation!==this.generation)return null;this.value=value;this.clock=new ReplayClock(value.trace);this.pending=false;return value;}
    catch(error){if(generation!==this.generation)return null;this.pending=false;throw error;}}
  download(){need(this.value&&!this.pending,'No verified recording loaded');this.clock.pause();return this.value;}
}
