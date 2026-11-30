"""Verify frozen height selection and its retained impaired-range counterexample."""
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'docs/phase-11/sensor-height-selection-evidence'
D=ROOT/'docs/phase-11/sensor-height-qualification-evidence'


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


cohorts=module('cohort_check','scripts/verify-sensor-cohorts.py');repair=cohorts.repair;sensor=repair.sensor;base=repair.base;numeric=repair.numeric
temporal=module('temporal_check','scripts/verify-sensor-temporal.py')


def impairment(data,pred):
    x=data['observation'];y=data['next_observation'];p=data['previous_observation'];errors=sensor.errors(data,pred)
    masks=dict(full_visibility=[sum(v[40:65])==25 for v in x],sparse_visibility=[5<=sum(v[40:65])<25 for v in x],
        current_unavailable=[sum(v[40:65])<5 for v in x],after_stale=[h and b[12]==0 and a[12]==1 for a,b,h in zip(x,p,data['history_present'])],
        newly_visible_target_diagnostic=[any(a[j]==0 and b[j]==1 for j in range(40,65)) for a,b in zip(x,y)],
        loading_target_diagnostic=[b[8]-a[8]>10 for a,b in zip(x,y)],unloading_target_diagnostic=[b[8]-a[8]<-10 for a,b in zip(x,y)])
    return {n:dict(metric=sensor.metric(errors,m),components={k:sum(a and e[k]>limit for a,e in zip(m,errors)) for k,limit in (('position',.05),('speed',.05),('carried',50),('height',.05))}) for n,m in masks.items()}


def selected(pred,threshold):return [threshold is not None and u and s<=threshold for u,s in zip(pred['input_usable'],pred['disagreement'])]


def variants(directory,split,data):
    pred={n:numeric.npz(directory/f'{split}-{n}.npz',('observation','disagreement','input_usable','expected_errors')) for n in ('learned','geometric')}
    for n in ('geometry_baseline','persistence'):pred[n]=numeric.npz(directory/f'{split}-{n}.npz',('observation','input_usable'))
    usable=[bool(x[12]==1 and x[11]<=.2+1e-9 and sum(x[40:65])>=5) for x in data['observation']]
    for p in pred.values():assert p['input_usable']==usable and len(p['observation'])==len(usable)
    for k in ('disagreement','input_usable','expected_errors'):assert pred['learned'][k]==pred['geometric'][k]
    for x,l,g,b,p in zip(data['observation'],*(pred[n]['observation'] for n in ('learned','geometric','geometry_baseline','persistence'))):
        assert g[:15]+g[40:65]==l[:15]+l[40:65] and g[15:40]==b[15:40]
        expected=x.copy();expected[13]+=.1;assert p==expected
    return pred


def verify():
    cr,data_splits=cohorts.verify();s=base.capsule(S,current=True);r=base.capsule(D,current=True)
    assert not s['runtime_admitted'] and not r['runtime_admitted'] and not r['privileged_inputs']
    assert s['plan']['evaluation_predictions']==s['selection']['evaluation_predictions']==0 and r['selection_before_evaluation']
    for record in (s,r):
        assert record['cost']['counts']==dict(updates=0,physical_queries=0,policy_queries=0) and record['cost']['wall_s']<=180
        assert record['plan']['cohort_report_sha256']==base.sha((cohorts.D/'report.json').read_bytes())
        assert record['plan']['checkpoint_sha256']==base.sha((ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt').read_bytes())
        assert record['plan']['base_checkpoint_sha256']==base.sha((ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt').read_bytes())
    assert (S/'selection.json').read_bytes()==(D/'selection.json').read_bytes()
    assert base.sha((S/'selection.json').read_bytes())==r['plan']['selection_sha256']
    assert base.sha((S/'report.json').read_bytes())==r['plan']['selection_report_sha256']
    assert s['selection']==r['selection']==json.loads((S/'selection.json').read_text())
    data,meta=data_splits['validation'];pred=variants(S,'validation',data)
    temporal.check_windows(data,numeric.npz(S/'validation-windows.npz',('indices',))['indices']);candidates=[]
    for mode in ('learned','geometric'):
        trades=[]
        for q in (10,25,50,75,90,100):
            threshold=sensor.percentile([v for v,u in zip(pred[mode]['disagreement'],pred[mode]['input_usable']) if u],q)
            mask=selected(pred[mode],threshold);m=repair.qualification(data,meta,pred[mode],mask,pred['persistence'],pred['geometry_baseline'])
            trades.append(dict(percentile=q,threshold=threshold,accepted=sum(mask),coverage=m['usable_coverage'],high_error=m['accepted']['high_mean'],result=m))
        chosen=max((t for t in trades if t['result']['gate_passed']),key=lambda t:t['accepted'],default=None)
        repair.compare_nested(dict(tradeoffs=trades,chosen=chosen),s['methods'][mode]['calibration'])
        sensor.compare(sensor.metric(sensor.errors(data,pred[mode])),s['methods'][mode]['raw'])
        repair.compare_nested(impairment(data,pred[mode]),s['methods'][mode]['impairment'])
        if chosen:candidates.append((chosen['accepted'],-chosen['high_error'],mode=='geometric',mode,chosen))
    winner=max(candidates,default=None);decision=s['selection']
    assert decision['mode']==(winner[3] if winner else None) and decision['threshold']==(winner[4]['threshold'] if winner else None)
    assert decision['validation_dataset_sha256']==cr['datasets']['validation']['logical_sha256']
    data,meta=data_splits['evaluation'];pred=variants(D,'evaluation',data)
    temporal.check_windows(data,numeric.npz(D/'evaluation-windows.npz',('indices',))['indices'])
    for mode in ('learned','geometric'):
        mask=selected(pred[mode],decision['threshold']);m=repair.qualification(data,meta,pred[mode],mask,pred['persistence'],pred['geometry_baseline'])
        m['all_regimes']=impairment(data,pred[mode]);ids={e['id'] for e in meta if e['family']=='range_impaired'}
        keep=[i for i,v in enumerate(data['recording_id']) if v in ids]
        dd={k:[v[i] for i in keep] for k,v in data.items()};pp={k:[v[i] for i in keep] for k,v in pred[mode].items()}
        m['impaired_range']=impairment(dd,pp);repair.compare_nested(m,r['methods'][mode])
    chosen=decision['mode'];assert r['gate_passed']==bool(chosen and r['methods'][chosen]['gate_passed'])
    assert r['supported_families']==([f['family'] for f in r['methods'][chosen]['families'] if f['supported']] if r['gate_passed'] else [])
    mask=selected(pred[chosen or 'geometric'],decision['threshold'])
    repair.compare_nested({mode:sensor.metric(sensor.errors(data,p),mask) for mode,p in pred.items()},r['common_rows'])
    for split,directory in (('validation',ROOT/'docs/phase-11/sensor-temporal-evidence'),('evaluation',ROOT/'docs/phase-11/sensor-temporal-completion-evidence')):
        old=numeric.npz(directory/f'{split}.npz',repair.KEYS)
        learned=numeric.npz(directory/f'{split}-temporal.npz',('observation','disagreement','input_usable','expected_errors'))
        geometry=numeric.npz(directory/f'{split}-geometry_baseline.npz',('observation',))
        geometric={k:v for k,v in learned.items()};geometric['observation']=[a[:15]+b[15:40]+a[40:65] for a,b in zip(learned['observation'],geometry['observation'])]
        repair.compare_nested({n:impairment(old,p) for n,p in (('learned',learned),('geometric',geometric))},s['consumed_diagnosis'][split])
    print('Height comparison: geometric selection frozen before held-out forecasts; blocked/rubble pass; retained impaired-range speed counterexample; no runtime admission')
    return r


if __name__=='__main__':verify()
