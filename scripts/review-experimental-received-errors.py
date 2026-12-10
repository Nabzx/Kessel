"""Derive corrected received-error inspection without retraining or replay."""

import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];D=ROOT/'docs/phase-11/experimental-realism'
sys.path.insert(0,str(ROOT/'training'))
from kessel_experimental.received_errors import errors
from kessel_experimental.recordings import saved_recordings
from kessel_experimental.scoring import canonical_observation


def report():
    world=json.loads((D/'world-study/report.json').read_bytes());learning=json.loads((D/'learning-study/report.json').read_bytes())
    targets={}
    for entry,trace in saved_recordings(ROOT/'docs/phase-11/recorded-sensor-demo'):
        if entry['forecasts_enabled']:continue
        for i,frame in enumerate(trace['frames']):
            _,_,mask=canonical_observation(frame['observation']);targets[(entry['id'],i)]=int(sum(mask))
    corrected_world=[]
    for partition in ('validation','test'):
        for row in world[partition]:
            count=targets[(row['trajectory'],row['decision']+row['horizon'])]
            values=dict(row['errors'])
            if not count:values['height_mae_m']=None
            corrected_world.append(dict(partition=partition,trajectory=row['trajectory'],decision=row['decision'],
                objective=row['objective'],teacher_forced=row['teacher_forced'],horizon=row['horizon'],
                target_valid_cells=count,errors=values,acceptance=row.get('accepted')))
    corrected_learning=[];sources={}
    for path in sorted((D/'learning-study').glob('*.json.gz')):
        raw=path.read_bytes();case=json.loads(gzip.decompress(raw));sources[path.name]=hashlib.sha256(raw).hexdigest()
        for i,frame in enumerate(case['frames']):
            f=frame['forecast']
            if f is None:continue
            interval=frame['next_state'][10]-frame['t_s']
            values=errors(f['prediction'],frame['next_observation'],interval)
            if (values is None)!=(f['received_error'] is None):raise ValueError('partial horizon interpretation differs')
            corrected_learning.append(dict(trace=path.name,decision=i,accepted=f['accepted'],
                received_errors=values,raw_high_error=f['received_error']['high_error'] if f['received_error'] else None))
    source_reports={name:hashlib.sha256((D/name).read_bytes()).hexdigest() for name in
                    ('world-study/report.json','learning-study/report.json')}
    return dict(kind='corrected_experimental_received_error_review_v1',source_reports=source_reports,
        trace_sources=sources,world_rows=corrected_world,learning_rows=corrected_learning,
        world_empty_height_withheld=sum(r['target_valid_cells']==0 for r in corrected_world),
        learning_empty_height_withheld=sum(r['received_errors'] is not None and r['received_errors']['target_valid_cells']==0 for r in corrected_learning),
        partial_intervals_withheld=sum(r['received_errors'] is None for r in corrected_learning),
        model_inference_calls=0,new_physical_decisions=0,training_updates=0,gate_changes=0,
        reviewer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scorer_sha256=hashlib.sha256((ROOT/'training/kessel_experimental/received_errors.py').read_bytes()).hexdigest())


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args()
    result=report();path=D/'corrected-received-errors.json'
    if args.check:
        spec=importlib.util.spec_from_file_location('realism_comparison',ROOT/'scripts/audit-experimental-realism.py')
        checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
        mismatch=checker.mismatch(json.loads(path.read_bytes()),result)
        if mismatch:raise SystemExit('corrected received inspection differs: '+mismatch)
    else:path.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(f"Received inspection: withhold {result['world_empty_height_withheld']} world and {result['learning_empty_height_withheld']} runtime empty-target heights; gates unchanged")


if __name__=='__main__':main()
