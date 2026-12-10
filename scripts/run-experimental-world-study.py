"""Execute the pre-registered consumed-recording dynamics comparison once."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
import torch

from kessel_experimental.budget import Budget
from kessel_experimental.qualification import canonical_digest,validate_plan
from kessel_experimental.recordings import strict_json
from kessel_experimental.world_study import calibrate,dataset,evaluate,fit_models

OUT=ROOT/'docs/phase-11/experimental-realism/world-study'


def main():
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    plan=strict_json((OUT/'plan.json').read_bytes())
    if (OUT/'report.json').exists():raise SystemExit('world study already executed; never reuse final data for tuning')
    trajectories,partitions=dataset(ROOT/'docs/phase-11/recorded-sensor-demo')
    if plan['datasets']!=partitions:raise ValueError('frozen whole-trajectory partition differs')
    consumed=[t['source_sha256'] for t in trajectories]
    checked=validate_plan(plan,ROOT,consumed_sha256=consumed)
    budget=Budget(plan['budget'])
    def progress(objective,seed,curve,model):
        (OUT/'progress.json').write_text(json.dumps(dict(objective=objective,seed=seed,curve=curve,cost=budget.report()),indent=2)+'\n')
        if len(curve)%4==0:torch.save(dict(plan_sha256=checked['plan_sha256'],objective=objective,seed=seed,
            updates=len(curve),weights=model.state_dict()),OUT/'partial.pt')
    try:
        models,curves=fit_models(trajectories,plan,budget,progress)
        checkpoints={}
        for objective,members in models.items():
            for seed,model in zip(plan['hyperparameters']['ensemble_seeds'],members):
                name=f'{objective}-{seed}.pt';path=OUT/name
                torch.save(dict(plan_sha256=checked['plan_sha256'],objective=objective,seed=seed,weights=model.state_dict()),path)
                checkpoints[name]=hashlib.sha256(path.read_bytes()).hexdigest()
        validation=evaluate(models,trajectories,'validation',budget,stride=plan['hyperparameters']['evaluation_stride'])
        calibration=calibrate(validation,plan['hyperparameters']['minimum_coverage'],plan['hyperparameters']['maximum_error'])
        (OUT/'validation-calibration.json').write_text(json.dumps(calibration,indent=2,sort_keys=True)+'\n')
        calibration_sha=hashlib.sha256((OUT/'validation-calibration.json').read_bytes()).hexdigest()
        # Final consumed test diagnostics happen only after the threshold file
        # exists. No model or threshold is subsequently changed.
        test=evaluate(models,trajectories,'test',budget,stride=plan['hyperparameters']['evaluation_stride'])
        for row in test:
            row['accepted']=row['input_usable'] and calibration['threshold'] is not None and row['load_disagreement']<=calibration['threshold']
        families={}
        for family in sorted({r['family'] for r in test}):
            subset=[r for r in test if r['family']==family and r['objective']=='multi_step' and not r['teacher_forced'] and r['horizon']==1]
            accepted=[r for r in subset if r['accepted']]
            families[family]=dict(rows=len(subset),accepted=len(accepted),high_errors=sum(r['errors']['high_error'] for r in accepted),
                accepted_high_error_fraction=sum(r['errors']['high_error'] for r in accepted)/len(accepted) if accepted else None,
                interval_coverage=sum(r['interval_load_covered'] for r in subset)/len(subset) if subset else None,
                interval_mean_width_kg=sum(r['interval_load_width_kg'] for r in subset)/len(subset) if subset else None)
        result=dict(kind='observed_multi_step_diagnostic_study_v1',complete=True,plan_sha256=checked['plan_sha256'],
            partitions=partitions,diagnostic_reuse=True,untouched_qualification=False,field_validation=False,
            curves=curves,checkpoints=checkpoints,calibration=calibration,calibration_sha256=calibration_sha,
            validation=validation,test=test,families=families,cost=budget.report(),
            event_metrics={event:dict(rows=sum(r[event] for r in test),
                high_errors=sum(r[event] and r['errors']['high_error'] for r in test))
                for event in ('transfer_event','stopping_event','slip_event','missing_range_event')},
            input_contract='past observed numeric channels, applied actions, proposed action; no privileged model features',
            priors=['physical scale constants','observed residual structure','bounded joints/load/speed','unit heading','elapsed clock'],
            uncertainty='uncalibrated diagonal numeric variance plus empirical ensemble disagreement; measured intervals are diagnostic')
    except Exception as error:
        result=dict(kind='observed_multi_step_diagnostic_study_v1',complete=False,plan_sha256=checked['plan_sha256'],
                    error=f'{type(error).__name__}: {error}',cost=budget.report(),qualification=False)
    raw=json.dumps(result,sort_keys=True,indent=2,allow_nan=False).encode()
    total=sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())+len(raw)
    if total>plan['budget']['evidence_bytes']:raise RuntimeError('evidence byte cap exceeded')
    (OUT/'report.json').write_bytes(raw+b'\n')
    (OUT/'files.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='files.json'},indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(complete=result['complete'],cost=result['cost'],output_bytes=total)))
    if not result['complete']:raise SystemExit(1)


if __name__=='__main__':main()
