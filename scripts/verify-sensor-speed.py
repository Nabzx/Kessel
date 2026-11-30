"""Independent speed-only selection, final lineage and unchanged gate checks."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import struct
import zipfile

ROOT=Path(__file__).resolve().parents[1];D=ROOT/'docs/phase-11/sensor-speed-qualification-evidence'


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


height=module('height_check','scripts/verify-sensor-height.py');repair=height.repair;base=repair.base;numeric=repair.numeric;sensor=repair.sensor
MODES={'blend50':.5,'causal':1.}


def final_lineage(r):
    data=numeric.npz(D/'evaluation.npz',repair.KEYS);meta=r['dataset']['episodes'];jobs=r['plan']['jobs'];cases=r['recordings'];offset=skipped=0
    assert len(jobs)==len(cases)==len(meta)==15 and {j['seed'] for j in jobs}=={19000,19001,19014}
    old_cr=json.loads((height.cohorts.D/'report.json').read_text());used=set(old_cr['plan']['consumed_bases'])|{e['seed'] for d in old_cr['datasets'].values() for e in d['episodes']}
    assert not used&{j['seed'] for j in jobs}
    with zipfile.ZipFile(D/'recordings.zip') as out:
        assert set(out.namelist())=={c['member'] for c in cases}
        for i,(job,case,e) in enumerate(zip(jobs,cases,meta)):
            raw=out.read(case['member']);assert base.sha(raw)==case['sha256'];h,*rows=[json.loads(v) for v in gzip.decompress(raw).splitlines()]
            assert h==case['header'] and h['source_case']['seed']==job['seed'] and h['source_case']['family']==job['family']
            assert h['source_archive']==job['archive'] and h['source_member']==job['trace'] and h['source_sha256']==job['sha256']
            with zipfile.ZipFile(ROOT/job['archive']) as z:source=z.read(job['trace'])
            assert base.sha(source)==job['sha256'];original=json.loads(gzip.decompress(source));frames=original['frames']
            if job['legacy']:
                assert original['seed']==job['seed'] and original['kind']=='blocked' and original['scene']==job['scene'] and job['scene']['obstacles']
            else:assert original['scenario']['seed']==job['seed'] and original['scenario']['family']==job['family']
            missing=int('observation' not in frames[-1])
            if missing:assert 'action' not in frames[-1];frames=frames[:-1]
            assert all('observation' in f for f in frames) and missing==case['omitted_missing_terminal_observations']
            partial=int(len(frames)>2 and frames[-1]['observation']['proprio'][13]-frames[-2]['observation']['proprio'][13]<.09)
            assert partial==case['omitted_partial_terminal_snapshots'] and len(rows)==len(frames)-partial
            values=[sensor.observation(row,h) for row in rows];assert e['start']==offset and e['id']==i
            for j,row in enumerate(rows):
                packet=row['observation_packet'];assert packet['sequence']==j and row['applied_action']==frames[j].get('action')
                assert all(packet['channels'][n]['values']==frames[j]['observation'][n] for n in packet['channels'])
                if j==len(rows)-1:continue
                contiguous=.09<=rows[j+1]['use_time_s']-row['use_time_s']<=.11
                if row['applied_action'] is None or not contiguous:skipped+=1;continue
                past=j>0 and .09<=row['use_time_s']-rows[j-1]['use_time_s']<=.11 and rows[j-1]['applied_action'] is not None
                expected=dict(observation=values[j],action=row['applied_action'],previous_observation=values[j-1] if past else [0]*65,previous_action=rows[j-1]['applied_action'] if past else [0]*4,history_present=past,next_observation=values[j+1],recording_id=i)
                for k,v in expected.items():assert data[k][offset]==v,(i,j,k)
                offset+=1
            assert e['stop']==offset
    assert offset==r['dataset']['rows']==len(data['action']) and skipped==r['dataset']['skipped_intervals']
    assert repair.logical(D/'evaluation.npz',meta)==r['dataset']['logical_sha256']
    usable=[bool(x[12]==1 and x[11]<=.2+1e-9 and sum(x[40:65])>=5) for x in data['observation']];coverage=[]
    for family in height.cohorts.FAMILIES:
        es=[e for e in meta if e['family']==family];ids={e['id'] for e in es};hashes=set();count=0
        for x,a,y,i,u in zip(data['observation'],data['action'],data['next_observation'],data['recording_id'],usable):
            if i not in ids or not u:continue
            digest=base.sha(struct.pack('<134d',*(x+a+y)));assert digest not in hashes;hashes.add(digest);count+=1
        passed=count==0 if family=='range_dropout' else count>=(60 if family=='blocked' else 20)
        coverage.append(dict(family=family,usable_rows=count,unique_usable_rows=len(hashes),bases=sorted({e['seed'] for e in es}),passed=passed))
    assert coverage==r['coverage'] and all(c['passed'] for c in coverage)
    return data,meta


def predictions(split,data):
    p={n:numeric.npz(D/f'{split}-{n}.npz',('observation','disagreement','input_usable','expected_errors')) for n in MODES}
    for n in ('geometry_baseline','persistence'):p[n]=numeric.npz(D/f'{split}-{n}.npz',('observation','input_usable'))
    usable=[bool(x[12]==1 and x[11]<=.2+1e-9 and sum(x[40:65])>=5) for x in data['observation']]
    for v in p.values():assert len(v['observation'])==len(data['action']) and v['input_usable']==usable
    assert p['blend50']['disagreement']==p['causal']['disagreement'] and p['blend50']['expected_errors']==p['causal']['expected_errors']
    for i,(x,prev,past) in enumerate(zip(data['observation'],data['previous_observation'],data['history_present'])):
        expected=max(-1.5,min(2,x[4]+(x[4]-prev[4] if past else 0)))
        assert math.isclose(p['causal']['observation'][i][4],expected,abs_tol=1e-12)
        assert p['blend50']['observation'][i][:4]+p['blend50']['observation'][i][5:]==p['causal']['observation'][i][:4]+p['causal']['observation'][i][5:]
        original=p['geometry_baseline']['observation'][i][4]
        assert math.isclose(p['blend50']['observation'][i][4],.5*original+.5*expected,abs_tol=1e-12)
    return p


def verify():
    r=base.capsule(D,current=True);assert r['cost']['counts']==dict(updates=0,physical_queries=0,policy_queries=0) and r['cost']['wall_s']<=180
    assert not r['runtime_admitted'] and not r['privileged_inputs'] and r['selection_before_evaluation']
    for path,digest in r['plan']['source_archives'].items():assert base.sha((ROOT/path).read_bytes())==digest
    assert r['plan']['validation_cohort_report_sha256']==base.sha((height.cohorts.D/'report.json').read_bytes())
    assert r['plan']['checkpoint_sha256']==base.sha((ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt').read_bytes())
    assert r['plan']['base_checkpoint_sha256']==base.sha((ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt').read_bytes())
    cohort=json.loads((height.cohorts.D/'report.json').read_text());data=numeric.npz(height.cohorts.D/'validation.npz',repair.KEYS);meta=cohort['datasets']['validation']['episodes']
    height.temporal.check_windows(data,numeric.npz(D/'validation-windows.npz',('indices',))['indices']);p=predictions('validation',data);candidates=[]
    for mode in MODES:
        trades=[]
        for q in (10,25,50,75,90,100):
            threshold=sensor.percentile([v for v,u in zip(p[mode]['disagreement'],p[mode]['input_usable']) if u],q);mask=height.selected(p[mode],threshold)
            m=repair.qualification(data,meta,p[mode],mask,p['persistence'],p['geometry_baseline'])
            trades.append(dict(percentile=q,threshold=threshold,accepted=sum(mask),coverage=m['usable_coverage'],high_error=m['accepted']['high_mean'],result=m))
        chosen=max((t for t in trades if t['result']['gate_passed']),key=lambda t:t['accepted'],default=None)
        repair.compare_nested(dict(tradeoffs=trades,chosen=chosen),r['validation'][mode]['calibration'])
        sensor.compare(sensor.metric(sensor.errors(data,p[mode])),r['validation'][mode]['raw']);repair.compare_nested(height.impairment(data,p[mode]),r['validation'][mode]['impairment'])
        if chosen:candidates.append((chosen['accepted'],-chosen['high_error'],mode=='blend50',mode,chosen))
    chosen=max(candidates,default=None);decision=r['selection'];assert decision==json.loads((D/'selection.json').read_text())
    assert decision['mode']==(chosen[3] if chosen else None) and decision['threshold']==(chosen[4]['threshold'] if chosen else None)
    assert decision['validation_dataset_sha256']==cohort['datasets']['validation']['logical_sha256']
    data,meta=final_lineage(r);height.temporal.check_windows(data,numeric.npz(D/'evaluation-windows.npz',('indices',))['indices']);p=predictions('evaluation',data)
    for mode in MODES:
        mask=height.selected(p[mode],decision['threshold']);m=repair.qualification(data,meta,p[mode],mask,p['persistence'],p['geometry_baseline']);m['all_regimes']=height.impairment(data,p[mode])
        repair.compare_nested(m,r['evaluation'][mode])
    mode=decision['mode'];assert r['gate_passed']==bool(mode and r['evaluation'][mode]['gate_passed'])
    assert r['supported_families']==([f['family'] for f in r['evaluation'][mode]['families'] if f['supported']] if r['gate_passed'] else [])
    print('Speed repair: only speed changed; 15 untouched historical recordings and long blocked coverage verified; final failed range/rubble gate retained')
    return r


if __name__=='__main__':verify()
