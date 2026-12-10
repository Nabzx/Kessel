"""Verify the complete bounded audit receipts without repeating their scan."""

import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/phase-11/experimental-realism'


def verify():
    result=json.loads((OUT/'reservation.json').read_bytes());files={};hits=[]
    compatible=json.loads((OUT/'compatible-reservation-scanners.json').read_bytes())['compatible_sha256']
    compatible.append(hashlib.sha256((ROOT/'scripts/reserve-experimental-cases.py').read_bytes()).hexdigest())
    with zipfile.ZipFile(OUT/'reservation-parts.zip') as z:
        if set(z.namelist())!=set(result['shard_receipts']) or len(z.infolist())!=4:
            raise ValueError('reservation shard set differs')
        if any(i.file_size>16*1024**2 for i in z.infolist()):raise ValueError('reservation receipt cap')
        for i in range(4):
            name=f'reservation-part-{i}.json';raw=z.read(name)
            if hashlib.sha256(raw).hexdigest()!=result['shard_receipts'][name]:raise ValueError('reservation receipt hash differs')
            part=json.loads(raw)
            if not part['scan_complete'] or part['shard']!=i or part['shards']!=4 or part['requested']!=result['requested']:
                raise ValueError('reservation coverage incomplete')
            if part['scanner_sha256'] not in compatible:raise ValueError('unknown scanner semantics')
            if part['wall_s']>90 or part['decoded_bytes']>4*1024**3 or part['examined_members']>100000:
                raise ValueError('reservation resource limit exceeded')
            for file in part['files']:
                if file['path'] in files:raise ValueError('audit scopes overlap')
                files[file['path']]=file['sha256']
            hits.extend(part['hits'])
    if files!=result['files']:raise ValueError('audit union differs')
    reserved=[s for s in result['requested'] if not any(h['seed']==s for h in hits)]
    if reserved!=result['reserved'] or not result['scan_complete'] or result['external_history_verified'] is not False:
        raise ValueError('unsupported unused provenance claim')
    for name,digest in files.items():
        if name.startswith('.local/'):continue # Historical local artifacts are retained by audit identity, not shipped.
        if name.endswith('.md') or name=='docs/phase-11/realism-learning-roadmap.json':
            continue # Historical prose/tracker snapshots can legitimately advance after reservation.
        path=ROOT/name
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('named baseline evidence changed: '+name)
    print(f"Reservation receipts: four complete disjoint scopes, {len(files)} paths, {len(reserved)} unused seeds within available evidence")


if __name__=='__main__':verify()
