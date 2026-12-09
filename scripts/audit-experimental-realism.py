"""Recompute consumed-recording diagnostics without inference or physical replay."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))

from kessel_experimental.contracts import Machine
from kessel_experimental.mechanics import longitudinal_run, relax_pile, static_stability
from kessel_experimental.recordings import audit_all, digest, strict_json

OUTPUT = ROOT/'docs/phase-11/experimental-realism/recorded-diagnostics.json'


def report():
    value = audit_all(ROOT/'docs/phase-11/recorded-sensor-demo')
    sources = [Path(__file__),*sorted((ROOT/'training/kessel_experimental').glob('*.py'))]
    sources += [ROOT/'training/kessel_training'/name for name in
                ('contracts.py','dynamics.py','environment.py','kinematics.py','pile.py',
                 'rewards.py','policy.py','ppo.py','wm_state.py')]
    value['sources'] = {p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in sources}
    plan = strict_json((OUTPUT.parent/'mechanics-probe-plan.json').read_bytes())
    runs = [longitudinal_run(plan['commands'],dt_s=dt) for dt in plan['step_sizes_s']]
    errors = [abs(v['x_m']-runs[-1]['x_m']) for v in runs]
    value['mechanical_test_bed'] = {
        'machine':Machine().manifest(),'plan':plan,'runs':runs,'reference':'finest numerical probe, not machine truth',
        'position_difference_from_finest_m':errors,
        'convergence_passed':errors[1] < errors[0] <= plan['maximum_coarse_difference_m'],
        'test_bed_integration_steps':sum(v['physical_substeps'] for v in runs),
        'settling':relax_pile([[0,0,0],[0,4,0],[0,0,0]]),
        'static_stability':static_stability(3500,1,0,3,grade_rad=0.1,cross_slope_rad=0.2)}
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    value = report()
    if args.check:
        if strict_json(OUTPUT.read_bytes()) != value:
            raise SystemExit('Experimental recorded diagnostics differ')
        print('Forty consumed recordings and isolated mechanical probes match; no inference or physical replay')
    else:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        OUTPUT.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
        print('Wrote',OUTPUT.relative_to(ROOT))


if __name__ == '__main__': main()
