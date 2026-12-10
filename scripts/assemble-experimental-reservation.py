"""Require every disjoint audit shard before issuing a complete reservation."""

import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/phase-11/experimental-realism'


def main():
    parts=[json.loads((OUT/f'reservation-part-{i}.json').read_bytes()) for i in range(4)]
    first=parts[0];seen={}
    compatible=json.loads((OUT/'compatible-reservation-scanners.json').read_bytes())['compatible_sha256']
    compatible.append(hashlib.sha256((ROOT/'scripts/reserve-experimental-cases.py').read_bytes()).hexdigest())
    for i,part in enumerate(parts):
        if part['shard']!=i or part['shards']!=4 or not part['scan_complete'] or part['requested']!=first['requested'] or part['baseline_commit']!=first['baseline_commit']:
            raise ValueError('incomplete or mismatched reservation shard')
        if part['scanner_sha256'] not in compatible:
            raise ValueError('reservation scanner changed between shards')
        if part['wall_s']>90 or part['decoded_bytes']>4*1024**3 or part['examined_members']>100000:
            raise ValueError('reservation shard exceeded its resource cap')
        for file in part['files']:
            if file['path'] in seen:raise ValueError('reservation scopes overlap')
            seen[file['path']]=file['sha256']
    tracked=subprocess.check_output(['git','ls-tree','-r','--name-only',first['baseline_commit'],'docs/phase-11','training'],cwd=ROOT,text=True).splitlines()
    expected={p for p in tracked if Path(p).suffix in {'.json','.jsonl','.npz','.pt','.zip','.gz','.py','.md','.txt'}}
    expected.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'.local').rglob('*') if p.is_file() and not p.is_symlink() and p.suffix in {'.json','.jsonl','.zip','.npz','.gz','.pt'})
    if set(seen)!=expected:raise ValueError('available evidence changed or scan coverage is incomplete')
    hits=[h for part in parts for h in part['hits']]
    result=dict(kind='experimental_complete_seed_reservation_v1',baseline_commit=first['baseline_commit'],
        requested=first['requested'],reserved=[s for s in first['requested'] if not any(h['seed']==s for h in hits)],
        hits=hits,scan_complete=True,external_history_verified=False,files=seen,
        shard_receipts={f'reservation-part-{i}.json':hashlib.sha256((OUT/f'reservation-part-{i}.json').read_bytes()).hexdigest() for i in range(4)},
        scope=first['scope'],decoded_bytes=sum(p['decoded_bytes'] for p in parts),
        cpu_threads=1,execution='four serial disjoint path-hash shards; each <=90 s and <=4 GiB')
    target=OUT/'reservation.json'
    if target.exists():raise ValueError('reservation already exists')
    target.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(dict(reserved=result['reserved'],files=len(seen),decoded_bytes=result['decoded_bytes'])))


if __name__=='__main__':main()
