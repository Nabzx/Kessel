"""Training-only affine calibration and a bounded local numeric log contract."""

import hashlib
import math
from pathlib import Path

from .contracts import number
from .qualification import canonical_digest, sha256
from .recordings import strict_json
from .sensors import CHANNELS


def fit(records, *, channel, unit, frame):
    if channel not in CHANNELS or (unit,frame) != CHANNELS[channel]:
        raise ValueError('calibration unit/frame differs from channel')
    if not isinstance(records,list) or not 3 <= len(records) <= 10000:
        raise ValueError('three to 10000 independent training calibration pairs required')
    identities = set()
    for row in records:
        if set(row) != {'id','partition','observed','reference','unit','frame','source_sha256'}:
            raise ValueError('calibration provenance missing')
        if row['partition'] != 'train' or (row['unit'],row['frame']) != (unit,frame):
            raise ValueError('calibration fits training records with matching units/frames only')
        if not isinstance(row['id'],str) or not row['id'] or row['id'] in identities:
            raise ValueError('duplicate or missing calibration identity')
        identities.add(row['id']); sha256(row['source_sha256'])
        number(row['observed']); number(row['reference'])
    xs,ys = [r['observed'] for r in records],[r['reference'] for r in records]
    n = len(xs); mx,my = math.fsum(xs)/n,math.fsum(ys)/n
    sxx = math.fsum((x-mx)**2 for x in xs)
    if sxx <= 1e-12: raise ValueError('rank-deficient calibration span')
    slope = math.fsum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx
    intercept = my-slope*mx
    residuals = [slope*x+intercept-y for x,y in zip(xs,ys)]
    variance = math.fsum(r*r for r in residuals)/(n-2)
    return dict(version='experimental-affine-calibration-1',channel=channel,unit=unit,frame=frame,
        slope=slope,intercept=intercept,training_records=n,training_manifest_sha256=canonical_digest(records),
        residuals=residuals,residual_rmse=math.sqrt(math.fsum(r*r for r in residuals)/n),
        slope_standard_error=math.sqrt(variance/sxx),
        intercept_standard_error=math.sqrt(variance*(1/n+mx*mx/sxx)),
        uncertainty_assumption='independent homoscedastic reference pairs; descriptive, not field calibration',
        field_validation=False)


def import_log(path, mapping, *, root):
    """JSONL numeric samples, explicit clock conversion and calibration per field."""
    root = Path(root).resolve(); path = Path(path)
    if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file():
        raise ValueError('log must be a regular file inside the repository')
    if path.stat().st_size > 16*1024**2: raise ValueError('external log exceeds 16 MiB')
    if set(mapping) != {'version','source_kind','clock','channels'} or mapping['version'] != 'experimental-log-map-1':
        raise ValueError('versioned channel and clock mappings required')
    if mapping['source_kind'] not in ('external_unvalidated','synthetic_fixture'):
        raise ValueError('source provenance required')
    clock = mapping['clock']
    if set(clock) != {'capture_field','receive_field','scale_s','offset_s'} or number(clock['scale_s']) <= 0:
        raise ValueError('explicit clock fields and positive seconds scale required')
    number(clock['offset_s'])
    channels = mapping['channels']
    if not isinstance(channels,dict) or not channels or not channels.keys() <= CHANNELS.keys():
        raise ValueError('supported channel mappings required')
    for name,spec in channels.items():
        if set(spec) != {'field','unit','frame','calibration_id','scale','offset'}:
            raise ValueError('channel calibration and unit/frame mapping required')
        if (spec['unit'],spec['frame']) != CHANNELS[name] or not isinstance(spec['calibration_id'],str) or not spec['calibration_id'].strip():
            raise ValueError('missing calibration identity or incompatible units/frame')
        if number(spec['scale']) == 0: raise ValueError('zero channel scale')
        number(spec['offset'])
    records = []; previous_capture = previous_receive = -1
    with path.open() as stream:
        for i,line in enumerate(stream):
            if i >= 10000 or len(line) > 65536: raise ValueError('log row budget exceeded')
            row = strict_json(line)
            allowed = {clock['capture_field'],clock['receive_field'],*(s['field'] for s in channels.values())}
            if set(row) != allowed: raise ValueError('unmapped or missing log fields')
            capture = number(row[clock['capture_field']])*clock['scale_s']+clock['offset_s']
            receive = number(row[clock['receive_field']])*clock['scale_s']+clock['offset_s']
            if not 0 <= capture <= receive or capture <= previous_capture or receive < previous_receive:
                raise ValueError('invalid, duplicate or reversed mapped clocks')
            values = {name:{'value':number(row[spec['field']])*spec['scale']+spec['offset'],
                           'unit':spec['unit'],'frame':spec['frame'],'calibration_id':spec['calibration_id']}
                      for name,spec in channels.items()}
            for sample in values.values(): number(sample['value'])
            records.append(dict(id=i,capture_s=capture,receive_s=receive,channels=values))
            previous_capture,previous_receive = capture,receive
    if not records: raise ValueError('empty log')
    return dict(version='experimental-imported-log-1',source_kind=mapping['source_kind'],
        input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),mapping_sha256=canonical_digest(mapping),
        field_validation=False,authenticated_origin=False,records=records)
