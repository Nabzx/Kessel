"""One-thread child process with a parent deadline and retained failure status."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--study',choices=('world','learning'),required=True);args=p.parse_args()
    script='run-experimental-world-study.py' if args.study=='world' else 'run-experimental-learning-study.py'
    folder='world-study' if args.study=='world' else 'learning-study'
    out=ROOT/'docs/phase-11/experimental-realism'/folder
    status=out/'parent-status.json'
    if status.exists():p.error('study status already exists; do not replace a consumed run')
    plan=json.loads((out/'plan.json').read_bytes());started=time.monotonic()
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',
             PYTHONPATH=str(ROOT/'training'),TMPDIR=str(ROOT/'.local'))
    deadline=plan['budget']['wall_s']+15
    try:
        with (out/'worker.log').open('w') as log:
            result=subprocess.run([str(ROOT/'training/.venv/bin/python'),str(ROOT/'scripts'/script)],cwd=ROOT,
                                  env=env,stdout=log,stderr=subprocess.STDOUT,timeout=deadline)
        value=dict(completed_process=True,returncode=result.returncode,parent_wall_s=time.monotonic()-started,
                   deadline_s=deadline,cpu_threads=1)
    except subprocess.TimeoutExpired:
        value=dict(completed_process=False,returncode=None,parent_wall_s=time.monotonic()-started,
                   deadline_s=deadline,cpu_threads=1,qualification=False,error='parent deadline exhausted; partial evidence retained')
    status.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n');print(json.dumps(value))
    if not value['completed_process'] or value['returncode']:raise SystemExit(1)


if __name__=='__main__':main()
