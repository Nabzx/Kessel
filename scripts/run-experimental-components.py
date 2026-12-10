"""Execute the frozen scalar sensor/replay checks and export consumed scorecards."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
from kessel_experimental.calibration import fit,import_log
from kessel_experimental.coverage import AXES,scorecards,validate_cell
from kessel_experimental.probe import Probe
from kessel_experimental.qualification import canonical_digest,validate_plan
from kessel_experimental.recordings import saved_recordings,strict_json
from kessel_experimental.sensors import Channel,SensorStream

OUT=ROOT/'docs/phase-11/experimental-realism/components'


def run(plan):
    checked=validate_plan(plan,ROOT)
    start=time.monotonic(); samples=0
    rows=[]
    for case in plan['hyperparameters']['faults']:
        sensor=SensorStream({'carried_kg':Channel('kg','scalar',**case['settings'])},seed=7)
        seen=[]; values=[]; commands=[]; truth=20.0
        for i in range(120):
            command=0.2+0.6*(i%10)/10
            truth+=command*0.13
            commands.append(command)
            sensor.capture({'carried_kg':truth},i/10);record=sensor.receive(i/10)
            channel=record['channels']['carried_kg'];samples+=1
            if channel['valid']: values.append(abs(channel['value']-truth))
            seen.append(record)
        maximum=max(values,default=None)
        passed=(maximum is None if case['name']=='dropout' else maximum is not None and maximum<=case['max_abs_error'])
        rows.append(dict(name=case['name'],passed=passed,valid_samples=len(values),samples=120,
            maximum_received_error=maximum,commands_sha256=canonical_digest(commands),
            records=seen,counts=sensor.counts))
    pairs=[dict(id=f'train-{i}',partition='train',observed=i,reference=2*i+3,
                unit='kg',frame='scalar',source_sha256=canonical_digest(['fixture',i])) for i in range(16)]
    calibration=fit(pairs,channel='carried_kg',unit='kg',frame='scalar')
    mapping=dict(version='experimental-log-map-1',source_kind='synthetic_fixture',
        clock=dict(capture_field='capture_ms',receive_field='receive_ms',scale_s=0.001,offset_s=0),
        channels={'carried_kg':dict(field='raw',unit='kg',frame='scalar',calibration_id=calibration['training_manifest_sha256'],
                                  scale=calibration['slope'],offset=calibration['intercept'])})
    with tempfile.TemporaryDirectory(dir=ROOT/'.local') as temporary:
        path=Path(temporary)/'fixture.jsonl'
        path.write_text(''.join(json.dumps(dict(capture_ms=i*100,receive_ms=i*100+10,raw=i))+'\n' for i in range(16)))
        imported=import_log(path,mapping,root=ROOT)
    probe=Probe(7);whole=[]
    for i in range(80):
        if i==40: snapshot=json.loads(json.dumps(probe.state_dict()))
        whole.append(probe.step(0.6 if i<50 else -0.3))
    resumed=Probe.restore(snapshot)
    tail=[resumed.step(0.6 if i<50 else -0.3) for i in range(40,80)]
    replay=tail==whole[40:] and probe.state_dict()==resumed.state_dict()
    cells=[];case_rows=[]
    for entry,trace in saved_recordings(ROOT/'docs/phase-11/recorded-sensor-demo'):
        cell_id='recorded-'+entry['pair']
        if not any(c['id']==cell_id for c in cells):
            scene=trace['scenario']['scene']
            perturbations={k:dict(value=scene[k],unit=AXES[k][0]) for k in AXES if k in scene}
            # Complete range loss masks occlusion by construction. Such exported
            # contexts are retained as a dropout-only observable test cell.
            if perturbations.get('dropout',{}).get('value')==1: perturbations.pop('occlusion',None)
            cells.append(validate_cell(dict(id=cell_id,family=trace['family'],severity='nominal' if trace['family']=='nominal' else 'severe',
                feasibility='expected_feasible' if trace['initial_admission']['supported'] else 'unknown',perturbations=perturbations)))
        forecast=entry['counts'];outcome=trace['outcome'];evaluation=trace['scenario_evaluation']
        case_rows.append(dict(id=entry['id'],cell=cell_id,family=trace['family'],
            controller=trace['source'],controller_checkpoint=trace['checkpoint_sha256'],
            forecast_source=trace['forecast_source'],forecast_checkpoint=trace['forecast_checkpoint_sha256'],
            source_sha256=entry['sha256'],criterion=evaluation['criterion'],passed=evaluation['passed'],
            success=outcome['full_success'],collision=outcome['collision'],truncated=outcome['reason']=='time_limit',
            incomplete=not outcome['done'] and evaluation['passed'] is None,
            delivered_kg=outcome['delivered_kg'],effort_proxy_j=trace['frames'][-1]['state'][12],
            prediction_comparisons=forecast['measured'],accepted_comparisons=forecast['accepted_measured'],
            high_errors=forecast['accepted_measured_high_error']))
    for severity,friction in [('mild',0.4),('severe',0.1)]:
        cells.append(validate_cell(dict(id='unmeasured-grip-'+severity,family='low_grip',severity=severity,
                                      feasibility='unknown',perturbations={'friction':dict(value=friction,unit='1')})))
    elapsed=time.monotonic()-start
    if samples>2400 or elapsed>plan['budget']['wall_s']:raise RuntimeError('component budget exhausted')
    result=dict(kind='experimental_component_evidence_v1',plan_sha256=checked['plan_sha256'],
        source_kind='synthetic_component_and_consumed_recorded',field_validation=False,new_loader_decisions=0,
        neural_calls=0,sensor_samples=samples+120,analytic_substeps=600,calibration=calibration,
        imported_fixture=imported,faults=rows,snapshot_replay=dict(passed=replay,snapshot=snapshot,tail=tail,
            accuracy_against_machine=False),coverage_matrix=dict(version='experimental-coverage-1',cells=cells),
        cases=case_rows,scorecards=scorecards(case_rows,cells))
    return result,elapsed


def export(result):
    paths={'report.json':json.dumps(result,sort_keys=True,indent=2,allow_nan=False).encode()}
    manifest=dict(kind='headless_experiment_inspection_v1',source_kind=result['source_kind'],
        field_validation=False,authenticated_origin=False,plan_sha256=result['plan_sha256'],
        files={name:hashlib.sha256(raw).hexdigest() for name,raw in paths.items()})
    paths['manifest.json']=json.dumps(manifest,sort_keys=True,indent=2).encode()
    target=OUT/'inspection.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,raw in sorted(paths.items()):
            info=zipfile.ZipInfo(name,date_time=(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,raw)
    with zipfile.ZipFile(target) as z:
        if set(z.namelist())!=set(paths):raise ValueError('inspection member set differs')
        for name,digest in manifest['files'].items():
            if hashlib.sha256(z.read(name)).hexdigest()!=digest:raise ValueError('inspection export hash differs')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args()
    plan=strict_json((OUT/'plan.json').read_bytes());result,wall=run(plan)
    path=OUT/'report.json'
    if args.check:
        # Scalar libm summaries are portable within the already specified bound.
        import importlib.util
        spec=importlib.util.spec_from_file_location('realism_audit',ROOT/'scripts/audit-experimental-realism.py')
        checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)
        difference=checker.mismatch(strict_json(path.read_bytes()),result)
        if difference:raise SystemExit('component evidence differs: '+difference)
    else:
        path.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n');export(result)
        (OUT/'cost.json').write_text(json.dumps(dict(wall_s=wall,output_bytes=path.stat().st_size),indent=2)+'\n')
    print(f"Component evidence: {len(result['faults'])} fault cases, exact replay={result['snapshot_replay']['passed']}, no loader or neural calls")


if __name__=='__main__':main()
