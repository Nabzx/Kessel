"""Audit declared complete training members and remaining reserved identities."""

import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/phase-11/experimental-realism/cycle-imitation'
sys.path.insert(0,str(ROOT/'training'))


def main():
    import torch
    from kessel_experimental.cycle_imitation import load_archived_training
    torch.set_num_threads(1)
    _,data=load_archived_training(ROOT)
    reservation_path=ROOT/'docs/phase-11/experimental-realism/reservation.json'
    previous_path=ROOT/'docs/phase-11/experimental-realism/learning-study/report.json'
    reservation=json.loads(reservation_path.read_bytes());previous=json.loads(previous_path.read_bytes())
    consumed=sorted({c['seed'] for c in previous['qualification']['cases']})
    requested={'validation':[9000139],'final':[9000161,9000181]}
    allocated={s for values in requested.values() for s in values}
    if not reservation['scan_complete'] or not allocated<=set(reservation['reserved']) or allocated&set(consumed):
        raise ValueError('new allocations are not unused in the retained reservation/consumption records')
    data['source_archive_sha256']=hashlib.sha256((ROOT/'docs/phase-11/phase-memory-evidence/artifacts.zip').read_bytes()).hexdigest()
    data['source_capsule_sha256']=hashlib.sha256((ROOT/'docs/phase-11/phase-memory-evidence/source.zip').read_bytes()).hexdigest()
    data['largest_episode_decisions']=max(c['decisions'] for c in data['episodes'])
    data['new_teacher_queries']=0
    data['reservation']=dict(allocated=requested,previously_consumed=consumed,
        reservation_sha256=hashlib.sha256(reservation_path.read_bytes()).hexdigest(),
        consumption_report_sha256=hashlib.sha256(previous_path.read_bytes()).hexdigest(),
        external_history_verified=False,scope='remaining original fully audited identities; no prior new-method execution uses these seeds')
    OUT.mkdir(parents=True,exist_ok=True)
    target=OUT/'data-audit.json'
    if target.exists():raise ValueError('data audit already exists')
    target.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
    print(json.dumps(dict(teacher_episodes=len(data['episodes']),successful=data['successful_deliveries'],
        rows=data['teacher_rows'],largest=data['largest_episode_decisions'],allocations=requested)))


if __name__=='__main__':main()
