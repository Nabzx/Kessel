"""Recompute consumed-recording diagnostics without inference or physical replay."""

import argparse
import json
import math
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
    sources = [Path(__file__),*[ROOT/'training/kessel_experimental'/name for name in
                ('__init__.py','contracts.py','mechanics.py','recordings.py','scoring.py')]]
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


def mismatch(expected, actual, path='$'):
    """Exact metadata/counts, with 1e-12 tolerance for libm-derived statistics."""
    if type(expected) is not type(actual): return path+': type differs'
    if isinstance(expected,dict):
        if expected.keys() != actual.keys(): return path+': keys differ'
        for key in expected:
            result = mismatch(expected[key],actual[key],path+'.'+key)
            if result: return result
        return None
    if isinstance(expected,list):
        if len(expected) != len(actual): return path+': length differs'
        for i,(a,b) in enumerate(zip(expected,actual)):
            result = mismatch(a,b,f'{path}[{i}]')
            if result: return result
        return None
    if isinstance(expected,float):
        equal = math.isclose(expected,actual,rel_tol=1e-12,abs_tol=1e-12)
    else: equal = expected == actual
    return None if equal else f'{path}: {expected!r} != {actual!r}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    value = report()
    if args.check:
        difference = mismatch(strict_json(OUTPUT.read_bytes()),value)
        if difference:
            raise SystemExit('Experimental recorded diagnostics differ: '+difference)
        print('Forty consumed recordings and isolated mechanical probes match; no inference or physical replay')
    else:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        OUTPUT.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
        print('Wrote',OUTPUT.relative_to(ROOT))


if __name__ == '__main__': main()
