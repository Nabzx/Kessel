"""Read-only source, budget, calibration and diagnostic-row receipt checks."""

import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
from kessel_experimental.qualification import canonical_digest,validate_splits,verify_sources

OUT=ROOT/'docs/phase-11/experimental-realism/world-study'


def verify():
    plan=json.loads((OUT/'plan.json').read_bytes());report=json.loads((OUT/'report.json').read_bytes())
    verify_sources(plan['sources'],ROOT)
    receipts=json.loads((OUT/'receipt-files.json').read_bytes())
    for name,digest in receipts.items():
        if Path(name).name!=name or hashlib.sha256((OUT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('world-study artifact differs')
    if report['plan_sha256']!=canonical_digest(plan) or not report['complete'] or report['untouched_qualification'] is not False:
        raise ValueError('world-study completion or lineage differs')
    if report['partitions']!=plan['datasets']:raise ValueError('model partitions differ')
    validate_splits(plan['datasets'],diagnostic_reuse=True,
                    consumed_sha256=[r['source_sha256'] for rows in plan['datasets'].values() for r in rows])
    for key in ('decisions','updates','model_rows','teacher_queries','wall_s','cpu_threads'):
        if report['cost'][key]>plan['budget'][key]:raise ValueError('world-study cost exceeded')
    for name,digest in report['checkpoints'].items():
        if receipts.get(name)!=digest:raise ValueError('world-model checkpoint identity differs')
    if len(report['checkpoints'])!=6:raise ValueError('ensemble member missing')
    calibration_path=OUT/'validation-calibration.json'
    if report['calibration_sha256']!=hashlib.sha256(calibration_path.read_bytes()).hexdigest():raise ValueError('calibration receipt differs')
    if report['calibration']!=json.loads(calibration_path.read_bytes()):raise ValueError('post-test threshold differs')
    threshold=report['calibration']['threshold']
    for row in report['test']:
        expected=row['input_usable'] and threshold is not None and row['load_disagreement']<=threshold
        if row['accepted']!=expected:raise ValueError('test acceptance changed after calibration')
    if not report['calibration']['passed'] and any(r['accepted'] for r in report['test']):
        raise ValueError('failed gate admitted test predictions')
    for objective in ('one_step','multi_step'):
        if len(report['curves'][objective])!=3 or any(len(r['curve'])!=16 for r in report['curves'][objective]):
            raise ValueError('failed or missing training seed hidden')
    parent=json.loads((OUT/'parent-status.json').read_bytes())
    if not parent['completed_process'] or parent['returncode']!=0 or parent['parent_wall_s']>parent['deadline_s']:
        raise ValueError('world-study parent did not complete')
    print('World-study receipts: six members, matched objectives, consumed splits and unchanged failed refusal gate verified')


if __name__=='__main__':verify()
