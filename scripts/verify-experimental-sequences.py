"""Check observed-only sequence construction on all forty consumed recordings."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
from kessel_experimental.qualification import canonical_digest
from kessel_experimental.recordings import saved_recordings, strict_json
from kessel_experimental.sequences import windows

OUTPUT = ROOT/'docs/phase-11/experimental-realism/sequence-audit.json'


def report():
    rows = []
    for entry,trace in saved_recordings(ROOT/'docs/phase-11/recorded-sensor-demo'):
        result = windows(trace,entry['sha256'])
        rows.append({'id':entry['id'],'source_sha256':entry['sha256'],'sequences':len(result['samples']),
                     'excluded':result['excluded'],'sequence_content_sha256':canonical_digest(result)})
    names = ['scripts/verify-experimental-sequences.py',
             'training/kessel_experimental/sequences.py','training/kessel_experimental/qualification.py',
             'training/kessel_experimental/recordings.py','training/kessel_experimental/scoring.py',
             'training/kessel_experimental/contracts.py','training/kessel_experimental/__init__.py']
    return {'kind':'consumed_observed_sequence_audit_v1','recordings':rows,
            'sequences':sum(r['sequences'] for r in rows),
            'excluded':{k:sum(r['excluded'][k] for r in rows) for k in ('warmup','clock_gap','partial_horizon')},
            'source_kind':'consumed_recorded_synthetic','new_unused_claim':False,
            'sources':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names},
            'new_physical_decisions':0,'training_updates':0,'model_inference_calls':0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    result = report()
    if args.check:
        if strict_json(OUTPUT.read_bytes()) != result: raise SystemExit('Observed sequence audit differs')
    else:
        OUTPUT.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(f"Observed sequence audit: {result['sequences']} causal windows across forty consumed recordings")


if __name__ == '__main__': main()
