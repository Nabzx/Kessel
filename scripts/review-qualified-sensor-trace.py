"""Read-only review of bounded qualified sensor traces. No simulator imports."""
import argparse
from collections import Counter
import contextlib
import gzip
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/'docs/phase-11/qualified-sensor-live-evidence'
LIMIT = 16*1024**2
SOURCE = 'noise_balanced_causal_stability_load_mixture'


def require(condition,message):
    if not condition: raise ValueError(message)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def unique(items):
        result = {}
        for key,value in items:
            require(key not in result,'duplicate JSON field'); result[key] = value
        return result
    def number(value):
        result = float(value); require(math.isfinite(result),'nonfinite JSON number'); return result
    def constant(value): raise ValueError('nonfinite JSON constant: '+value)
    return json.loads(raw,object_pairs_hook=unique,parse_float=number,parse_constant=constant)


def decode(raw):
    require(len(raw)<=LIMIT,'trace exceeds 16 MiB')
    if raw[:2]==b'\x1f\x8b':
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream: raw = stream.read(LIMIT+1)
    require(len(raw)<=LIMIT,'decoded trace exceeds 16 MiB')
    value = strict_json(raw); require(isinstance(value,dict),'trace object required'); return value


def local_path(path):
    path = Path(path).resolve(); require(path.is_relative_to(ROOT),'trace path must stay inside the repository'); return path


def read_local(path):
    path = local_path(path)
    require(path.is_file() and path.stat().st_size<=LIMIT,'trace file missing or exceeds 16 MiB')
    with path.open('rb') as stream: return stream.read(LIMIT+1)


def load_context():
    spec = importlib.util.spec_from_file_location('offline_sensor_runtime_check',ROOT/'scripts/verify-qualified-sensor-runtime.py')
    checker = importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)
    # Receipt verifiers print progress; the CLI's stdout remains one JSON object.
    with contextlib.redirect_stdout(io.StringIO()):
        checker.model.verify(); runtime = checker.verify()
    model = strict_json((checker.Q/'report.json').read_bytes()); selection = model['plan']['selection']
    control = ROOT/'docs/phase-11/harvest-qualification-evidence/fresh/report.json'
    feedback = strict_json(control.read_bytes())['plan']['feedback_sha256']
    return dict(runtime_sha256=runtime['plan']['runtime_sha256'],runtime_receipt_sha256=sha((D/'report.json').read_bytes()),
        model_receipt_sha256=sha((checker.Q/'report.json').read_bytes()),threshold=selection['threshold'],
        checkpoints={k:selection[k] for k in ('checkpoint_sha256','temporal_checkpoint_sha256','base_checkpoint_sha256')},
        control_qualification_sha256=sha(control.read_bytes()),feedback_sha256=feedback,
        scope=dict(controller='learned_linear',families=model['supported_families'],patterns=[None],initial_feasibility_required=True),
        members={v['trace']:v['sha256'] for c in runtime['cases'] for v in c['runs'].values()})


def saved_raw(member,context):
    require(member in context['members'],'unknown saved trace member')
    with zipfile.ZipFile(D/'traces.zip') as z:
        require(z.namelist().count(member)==1,'ambiguous saved trace member')
        require(z.getinfo(member).file_size<=LIMIT,'saved trace exceeds 16 MiB')
        raw = z.read(member)
    require(sha(raw)==context['members'][member],'saved trace hash differs'); return raw


def numeric(value): return type(value) in (int,float) and math.isfinite(value)


def vector(value,size,name):
    require(isinstance(value,list) and len(value)==size and all(numeric(v) for v in value),'invalid '+name); return value


def observation(value,predicted=False):
    mask_key = 'range_valid_probability' if predicted else 'range_valid'
    require(isinstance(value,dict) and set(value)=={'proprio','local_height_m',mask_key},'invalid observation channels')
    p = vector(value['proprio'],15,'proprio'); result = p.copy()
    for name in ('local_height_m',mask_key):
        grid = value[name]; require(isinstance(grid,list) and len(grid)==5,'invalid '+name)
        for row in grid: result.extend(vector(row,5,name))
    require(all(v>=0 for v in result[15:40]) and all(0<=v<=1 for v in result[40:]),'invalid height or range mask')
    require(p[11]>=0 and 0<=p[12]<=1 and 0<=p[14]<=1 and math.isclose(math.hypot(*p[2:4]),1,abs_tol=1e-5),'invalid proprio bounds')
    if predicted:
        require(-1.5<=p[4]<=2 and 0<=p[8]<=3500,'forecast outside recorded bounds')
    else:
        require(all(v in (0,1) for v in result[40:]) and p[12] in (0,1),'nonboolean range mask')
        age = p[13]-(p[13]-p[11]); mask = [v if age<=.2 else 0 for v in result[40:]]
        result[11] = age; result[12] = float(age<=.2 and any(mask))
        result[15:40] = [v*m for v,m in zip(result[15:40],mask)]; result[40:] = mask
    return result


def close(actual,expected,name):
    require(numeric(actual) and math.isclose(actual,expected,rel_tol=1e-8,abs_tol=1e-9),'inconsistent '+name)


def errors(q,target):
    mask = target[40:]; count = int(sum(mask)); pos = math.dist(q[:2],target[:2]); speed = abs(q[4]-target[4]); load = abs(q[8]-target[8])
    height = sum(abs(a-b)*m for a,b,m in zip(q[15:40],target[15:40],mask))/count if count else None
    return dict(position_m=pos,speed_m_s=speed,carried_kg=load,valid_height_mae_m=height,target_valid_cells=count,
        validity_brier=sum((a-b)**2 for a,b in zip(q[40:],mask))/25,freshness_brier=(q[12]-target[12])**2,
        within_recorded_error_limits=pos<=.05 and speed<=.05 and load<=50 and (height is None or height<=.05))


def distribution(values):
    values = sorted(values)
    if not values: return dict(count=0,mean=None,p50=None,p90=None,maximum=None)
    def percentile(p):
        at = (len(values)-1)*p; i = int(at); return values[i]+(values[min(i+1,len(values)-1)]-values[i])*(at-i)
    return dict(count=len(values),mean=sum(values)/len(values),p50=percentile(.5),p90=percentile(.9),maximum=values[-1])


def review(raw,context):
    value = decode(raw); digest = sha(raw)
    required = {'frames','outcome','scenario_evaluation','scenario','family','source','pattern','identity','mode','decision_s','export_kind',
        'applied_machine_commands','forecast_influences_action','forecast_source','forecasts_enabled','sensor_model_gate_passed','forecast_qualification',
        'forecast_model_checkpoints','forecast_checkpoint_sha256','runtime_sha256','sensor_study_sha256','sensor_runtime_receipt_sha256',
        'in_process_verification_only','control_qualification_sha256','checkpoint_sha256','sensor_model_scope','model_calls','initial_admission'}
    require(required<=value.keys(),'missing trace metadata')
    require(value['export_kind']=='executed_qualified_sensor_shadow_trace' and value['mode']=='live_synthetic' and value['decision_s']==.1,'unsupported trace kind')
    require(value['applied_machine_commands'] is False and value['forecast_influences_action'] is False,'shadow-only synthetic provenance required')
    require(value['forecast_source']==SOURCE and value['sensor_model_gate_passed'] is True and value['forecast_qualification']=='passed_recorded_scope','qualified sensor source required')
    require(value['runtime_sha256']==context['runtime_sha256'] and value['sensor_study_sha256']==context['model_receipt_sha256'],'runtime or model receipt reference differs')
    require(value['forecast_model_checkpoints']==context['checkpoints'] and value['forecast_checkpoint_sha256']==context['checkpoints']['checkpoint_sha256'],'forecast checkpoint reference differs')
    require(value['control_qualification_sha256']==context['control_qualification_sha256'] and value['source'] in ('learned_linear','reference'),'control source or qualification reference differs')
    require(value['checkpoint_sha256']==(context['feedback_sha256'] if value['source']=='learned_linear' else None),'control checkpoint reference differs')
    require(value['sensor_model_scope']==context['scope'] and type(value['forecasts_enabled']) is bool and type(value['in_process_verification_only']) is bool,'scope or mode differs')
    verification = value['in_process_verification_only']
    require(value['sensor_runtime_receipt_sha256']==(None if verification else context['runtime_receipt_sha256']),'runtime admission reference differs')
    scenario = value['scenario']; family = value['family']; pattern = value['pattern']; seed = scenario['seed']
    require(family in (*context['scope']['families'],'range_dropout','prepared_no_progress') and scenario['family']==family and type(seed) is int,'invalid scenario identity')
    require(pattern is None or family=='nominal' and pattern in ('recovery','carry_loss','stale_clearance','old_clearance','missing_clearance'),'invalid input pattern')
    if not verification: require(19000<=seed<=19999,'admitted trace seed outside practice range')
    initial = value['initial_admission']; require(type(initial['supported']) is bool and initial['controller_input'] is False,'invalid initial admission')
    supported = value['source']=='learned_linear' and pattern is None and family in context['scope']['families'] and initial['supported']
    frames = value['frames']; require(isinstance(frames,list) and 1<=len(frames)<=1001,'one to 1001 frames required')
    outcome = value['outcome']; evaluation = value['scenario_evaluation']; n = len(frames)-1
    require(type(outcome['decisions']) is int and outcome['decisions']==n,'decision count differs')
    require(type(outcome['done']) is bool and type(outcome['full_success']) is bool and (evaluation['passed'] is None or type(evaluation['passed']) is bool),'invalid outcome flags')
    require(evaluation['criterion'] in ('delivery','stop','accepted_refusal'),'invalid outcome criterion')
    counts = Counter(decisions=n); refusals = Counter(); owners = Counter(); measured = []; accepted_errors = []; history = []; calls = 0
    for i,frame in enumerate(frames):
        state = vector(frame['state'],102,'physical state'); current = observation(frame['observation'])
        require(type(frame['step_index']) is int and frame['step_index']==i,'step index differs')
        close(frame['t_s'],state[10],'physical clock'); close(current[13],frame['t_s'],'observation clock')
        if not i: close(frame['t_s'],0,'initial clock')
        require(all(v>=0 for v in state[7:10]+state[15:79]) and state[81]>0,'invalid material state')
        close(sum(state[15:79])*.25*state[81]+sum(state[7:10]),state[82],'material ledger')
        if i: vector(frame['last_action'],4,'last applied action')
        require(frame['last_action']==(frames[i-1]['action'] if i else None),'last applied action differs')
        if i:
            previous = frames[i-1]; require(previous['next_state']==state and previous['next_observation']==frame['observation'],'state or observation continuity differs')
            interval = frame['t_s']-previous['t_s']; require(interval>0 and interval<=.1+1e-7,'nonconsecutive physical clock')
        if i==n:
            require(frame['forecast']==(frames[i-1]['forecast'] if i else None),'final forecast differs from last issued forecast')
            break
        action = vector(frame['action'],4,'normalised action'); require(all(abs(v)<=1 for v in action),'action outside normalised bounds')
        require(action==vector(frame['supervision']['applied_action'],4,'supervised action'),'applied action differs from supervision')
        owners[frame['supervision']['proposal_source']] += 1
        target = observation(frames[i+1]['observation']); next_state = vector(frame['next_state'],102,'next physical state')
        transfer = frame['transfer']; loaded,delivered,spilled = (transfer[k] for k in ('loaded_kg','delivered_kg','spilled_kg'))
        require(all(numeric(v) and v>=-1e-8 for v in (loaded,delivered,spilled)),'invalid material transfer')
        close(next_state[8]-state[8],delivered,'delivered transfer'); close(next_state[9]-state[9],spilled,'spilled transfer')
        close(next_state[7]-state[7],loaded-delivered-spilled,'carried transfer')
        f = frame['forecast']; require(isinstance(f,dict),'decision forecast required')
        require(f['source']==SOURCE and f['model_gate_passed'] is True and f['privileged_inputs'] is False and f['influences_action'] is False,'forecast source differs')
        require(f['enabled'] is value['forecasts_enabled'] and type(f['available']) is bool and type(f['accepted']) is bool,'forecast flags differ')
        close(f['produced_at_s'],current[13],'forecast clock'); require(f['for_decision']==i and type(f['for_decision']) is int,'forecast decision differs')
        close(f['nominal_horizon_s'],.1,'forecast horizon'); close(f['threshold'],context['threshold'],'score threshold')
        if history and abs(history[0]-current[13]+.1)>1e-7: history = []
        history = [current[13],*history][:6]
        require(f['history_times_s']==history and type(f['history_samples']) is int and f['history_samples']==len(history) and f['history_reset'] is None,'causal history differs')
        usable = current[12]==1 and current[11]<=.2+1e-9 and sum(current[40:])>=5
        require(f['input_usable'] is usable and f['context_supported'] is supported,'input usability or scope differs')
        eligible = value['forecasts_enabled'] and usable and supported; calls += eligible
        reason = 'disabled' if not value['forecasts_enabled'] else 'range_unavailable' if not usable else 'outside_recorded_scope' if not supported else None
        if reason is not None: require(not f['available'] and f['refusal_reason']==reason,'refusal reason differs')
        elif not f['available']: require(f['refusal_reason'] in ('model_error','invalid_output'),'missing model failure refusal')
        require(not f['available'] or eligible,'forecast available outside scope')
        interval = target[13]-current[13]; close(f['actual_interval_s'],interval,'comparison interval')
        if f['refusal_reason'] is not None: refusals[f['refusal_reason']] += 1
        if not f['available']:
            require(not f['accepted'] and all(f[k] is None for k in ('observation','render_pose','disagreement','original_model_error_scores','measured_error')),'fabricated unavailable forecast')
            require(f['comparison_scope']=='forecast_unavailable','unavailable comparison differs'); continue
        counts['available'] += 1; q = observation(f['observation'],predicted=True)
        score = f['disagreement']; require(numeric(score) and score>=0,'invalid empirical score')
        vector(f['original_model_error_scores'],4,'original model error scores'); require(all(v>=0 for v in f['original_model_error_scores']),'negative model error score')
        require(isinstance(f['known_priors'],list) and all(isinstance(v,str) for v in f['known_priors']) and isinstance(f['score_source'],str),'missing forecast provenance')
        require(f['accepted'] is (score<=context['threshold']) and f['refusal_reason']==(None if f['accepted'] else 'score_above_threshold'),'acceptance differs from current score')
        counts['accepted'] += f['accepted']; close(q[13],current[13]+.1,'predicted clock')
        pose = vector(f['render_pose'],7,'forecast pose')
        for a,b in zip(pose,[q[0],q[1],math.atan2(q[2],q[3]),*q[4:8]]): close(a,b,'forecast pose')
        if abs(interval-.1)>1e-7:
            require(f['measured_error'] is None and f['comparison_scope']=='partial_interval_outside_sensor_horizon','partial interval claims a full-horizon error')
            counts['partial_withheld'] += 1; continue
        require(f['comparison_scope']=='next_received_numeric_observation','received comparison scope differs')
        expected = errors(q,target); actual = f['measured_error']; require(isinstance(actual,dict) and set(actual)==set(expected),'received error fields differ')
        for key,v in expected.items():
            if v is None: require(actual[key] is None,'height error without valid target')
            elif type(v) is bool: require(actual[key] is v,'measured limit classification differs')
            else: close(actual[key],v,'received '+key)
        measured.append(expected)
        if f['accepted']: accepted_errors.append(expected)
    final = frames[-1]['state']
    for name,index in (('carried_kg',7),('delivered_kg',8),('spilled_kg',9),('cycle_s',10)): close(outcome[name],final[index],'outcome '+name)
    require(not outcome['full_success'] or outcome['done'] and not outcome['collision'] and outcome['delivered_kg']>=2000,'unsupported delivery success')
    require(type(value['model_calls']) is int and value['model_calls']==calls,'model call count differs')
    hold = evaluation.get(evaluation['criterion']) if evaluation['criterion']!='delivery' else None
    finished = outcome['done'] or hold is not None
    if 'playback' in value: require(value['playback']['finished'] is finished,'playback completion differs')
    require(type(evaluation['passed']) is bool if finished else evaluation['passed'] is None,'unfinished or finished evaluation flag differs')
    if hold is not None:
        require(isinstance(hold,dict) and type(hold.get('passed')) is bool,'invalid hold result')
        require(evaluation['passed']==(hold['passed'] and not outcome['collision']),'hold evaluation differs')
    if evaluation['criterion']=='delivery' and evaluation['passed']: require(outcome['full_success'],'delivery evaluation without successful delivery')
    for prefix,rows in (('measured',measured),('accepted_measured',accepted_errors)):
        counts[prefix] = len(rows); counts[prefix+'_high_error'] = sum(not r['within_recorded_error_limits'] for r in rows)
    metrics = ('position_m','speed_m_s','carried_kg','valid_height_mae_m')
    summaries = {label:{k:distribution([row[k] for row in rows if row[k] is not None]) for k in metrics} for label,rows in (('all_available',measured),('accepted_only',accepted_errors))}
    member = next((k for k,v in context['members'].items() if v==digest),None)
    return dict(kind='qualified_sensor_trace_review_v1',input_sha256=digest,
        lineage='exact_verified_capsule_member' if member else 'consistent_receipt_references_only',saved_member=member,
        authenticity='exact saved bytes' if member else 'not authenticated; values and receipt references checked only',
        independent_physical_replay=False,field_validation=False,forecast_influences_action=False,
        case=dict(family=family,source=value['source'],pattern=pattern,seed=seed),finished=finished,
        forecasts_enabled=value['forecasts_enabled'],in_process_verification_only=verification,empirical_score_threshold=context['threshold'],
        outcome=dict(criterion=evaluation['criterion'],passed_as_recorded=evaluation['passed'] if finished else None,
            full_success=outcome['full_success'],delivered_kg=outcome['delivered_kg'],reason=outcome['reason']),
        counts={k:counts[k] for k in ('decisions','available','accepted','partial_withheld','measured','measured_high_error','accepted_measured','accepted_measured_high_error')},
        model_calls=calls,refusals=dict(sorted(refusals.items())),recorded_proposal_sources=dict(sorted(owners.items())),received_errors=summaries,
        runtime_receipt_sha256=context['runtime_receipt_sha256'],sensor_study_sha256=context['model_receipt_sha256'])


def audit(context):
    rows = [review(saved_raw(name,context),context) for name in sorted(context['members'])]
    totals = {k:sum(r['counts'][k] for r in rows) for k in rows[0]['counts']}
    return dict(kind='qualified_sensor_saved_trace_audit_v1',reviewer_sha256=sha(Path(__file__).read_bytes()),
        archive_sha256=sha((D/'traces.zip').read_bytes()),runtime_receipt_sha256=context['runtime_receipt_sha256'],
        source_kind='recorded_synthetic',new_physical_decisions=0,training_updates=0,model_inference_calls=0,browsers_started=0,sockets_bound=0,
        cases=len(rows),totals=totals,traces=rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--trace',type=Path); choice.add_argument('--saved',metavar='MEMBER'); choice.add_argument('--audit',action='store_true')
    parser.add_argument('--check',type=Path,help='compare a saved audit; requires --audit'); args = parser.parse_args(argv)
    try:
        require(args.audit or args.check is None,'--check requires --audit')
        # Reject missing, escaped or oversized input before the evidence checks.
        raw = read_local(args.trace) if args.trace else None
        if raw is not None: decode(raw)
        context = load_context()
        result = audit(context) if args.audit else review(saved_raw(args.saved,context) if args.saved else raw,context)
        if args.check:
            require(strict_json(read_local(args.check))==result,'saved trace audit differs')
            print('Qualified sensor trace audit: forty saved traces checked without inference or physics')
        else: print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
        return 0
    except (ValueError,KeyError,TypeError,IndexError,OSError,EOFError,RecursionError,AssertionError,zipfile.BadZipFile,zlib.error) as error:
        print('Trace review refused: '+str(error),file=sys.stderr); return 1


if __name__=='__main__': sys.exit(main())
