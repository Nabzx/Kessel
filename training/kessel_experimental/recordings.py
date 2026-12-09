"""Bounded read-only experiments on consumed recorded-synthetic evidence."""

from collections import Counter
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

from .contracts import number
from .scoring import canonical_observation, observation_errors, summary, vector

LIMIT = 16*1024**2
METRICS = ('position_m','speed_m_s','carried_kg','valid_height_mae_m')


def digest(raw): return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(entries):
        result = {}
        for key,value in entries:
            if key in result: raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def invalid(value): raise ValueError("non-finite JSON number")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid,
                      parse_float=lambda v:number(float(v)))


def read_bounded(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("recording must be a bounded regular file")
    with path.open('rb') as stream: raw = stream.read(LIMIT+1)
    if len(raw) > LIMIT: raise ValueError("recording size cap exceeded")
    return raw


def saved_recordings(directory):
    directory = Path(directory).resolve()
    raw = read_bounded(directory/'catalogue.json')
    catalogue = strict_json(raw)
    entries = catalogue['entries']
    if not isinstance(entries,list) or len(entries) != 40:
        raise ValueError("expected the complete forty-recording catalogue")
    ids = set()
    for entry in entries:
        if entry['id'] in ids: raise ValueError("duplicate recording identity")
        ids.add(entry['id'])
        path = directory/entry['file']
        if not path.resolve().is_relative_to(directory) or any(p.is_symlink() for p in (path,*path.parents)):
            raise ValueError("recording path escaped or uses a symlink")
        compressed = read_bounded(path)
        if len(compressed) != entry['bytes'] or digest(compressed) != entry['sha256']:
            raise ValueError("recording differs from catalogue identity")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
            decoded = stream.read(LIMIT+1)
        if len(decoded) > LIMIT: raise ValueError("decoded recording cap exceeded")
        trace = strict_json(decoded)
        if len(trace['frames']) != entry['frames'] or not 1 <= len(trace['frames']) <= 1001:
            raise ValueError("frame count differs")
        yield entry,trace


def mechanical_audit(trace):
    violations = Counter()
    residuals, accelerations, rates = [],[],[[],[],[]]
    worst = None
    frames = trace['frames']
    for i,frame in enumerate(frames):
        s = vector(frame['state'],102)
        residual = math.fsum(s[15:79])*0.25*s[81]+math.fsum(s[7:10])-s[82]
        residuals.append(abs(residual))
        if worst is None or abs(residual) > worst['absolute_kg']:
            worst = {'frame':i,'absolute_kg':abs(residual)}
        violations['negative_material'] += int(min(s[7:10]+s[15:79]) < -1e-6)
        violations['capacity_excess'] += int(s[7] > 3500+1e-3)
        violations['speed_envelope'] += int(not -1.5-1e-3 <= s[3] <= 2+1e-3)
        violations['joint_envelope'] += int(not (-0.6-1e-3 <= s[4] <= 0.6+1e-3 and
            -0.1-1e-3 <= s[5] <= 1.1+1e-3 and -0.7-1e-3 <= s[6] <= 1+1e-3))
        violations['mass_balance'] += int(abs(residual) > 1e-5)
        if i:
            before = frames[i-1]['state']
            dt = s[10]-before[10]
            if not 0 < dt <= 0.1+1e-7: raise ValueError("non-consecutive physical clock")
            accelerations.append(abs(s[3]-before[3])/dt)
            for j in range(3): rates[j].append(abs(s[4+j]-before[4+j])/dt)
    return {'states':len(frames),'violations':dict(violations),'mass_residual_kg':summary(residuals),
            'worst_mass_frame':worst,'absolute_acceleration_m_s2':summary(accelerations),
            'absolute_joint_rates_rad_s':[summary(v) for v in rates]}


def sensor_audit(trace):
    errors = {k:[] for k in ('position_m','speed_m_s','carried_kg','age_s','valid_cells')}
    for frame in trace['frames']:
        p,_,mask = canonical_observation(frame['observation'])
        s = frame['state']
        for key,value in [('position_m',math.dist(p[:2],s[:2])),('speed_m_s',abs(p[4]-s[3])),
                          ('carried_kg',abs(p[8]-s[7])),('age_s',p[11]),('valid_cells',sum(mask))]:
            errors[key].append(value)
    return {k:summary(v) for k,v in errors.items()}


def forecast_audit(trace):
    rows = []
    unavailable = partial = 0
    for frame,target_frame in zip(trace['frames'],trace['frames'][1:]):
        forecast = frame['forecast']
        if not forecast['available']:
            unavailable += 1; continue
        dt = target_frame['t_s']-frame['t_s']
        target = target_frame['observation']
        model = observation_errors(forecast['observation'],target,interval_s=dt)
        persistence = observation_errors(frame['observation'],target,interval_s=dt)
        if model is None:
            partial += 1; continue
        for metric in METRICS:
            value,retained = model[metric],forecast['measured_error'][metric]
            if (value is None) != (retained is None) or (value is not None and not math.isclose(value,retained,rel_tol=1e-8,abs_tol=1e-9)):
                raise ValueError("new scorer differs from frozen received metric")
        rows.append({'accepted':forecast['accepted'],'model':model,'persistence':persistence})
    def aggregate(selected):
        return {arm:{k:summary(row[arm][k] for row in selected) for k in METRICS}
                for arm in ('model','persistence')}
    return {'complete_pairs':len(rows),'unavailable':unavailable,'partial_withheld':partial,
            'all_complete':aggregate(rows),'accepted_complete':aggregate([r for r in rows if r['accepted']])}


def audit_all(directory):
    rows = []
    for entry,trace in saved_recordings(directory):
        rows.append({'id':entry['id'],'pair':entry['pair'],'sha256':entry['sha256'],
                     'normalised_json_sha256':digest(json.dumps(trace,sort_keys=True,separators=(',',':'),allow_nan=False).encode()),
                     'identity':trace['identity'],'case':entry['case'],'forecasts_enabled':trace['forecasts_enabled'],
                     'prior_use':'consumed_runtime_control_regression','untouched':False,
                     'outcome':entry['outcome'],'mechanics':mechanical_audit(trace),
                     'sensors':sensor_audit(trace),'forecast':forecast_audit(trace)})
    return {'kind':'experimental_recorded_diagnostics_v1','source_kind':'recorded_synthetic',
            'catalogue_sha256':digest(read_bounded(Path(directory)/'catalogue.json')),
            'new_physical_decisions':0,'model_inference_calls':0,'training_updates':0,
            'field_validation':False,'qualification':False,'browsers_started':0,'sockets_bound':0,
            'statistical_unit':'paired complete received transitions within each consumed episode; no independent-frame inference',
            'traces':rows}
