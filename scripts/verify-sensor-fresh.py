"""Independent acquisition lineage, resource accounting and frozen sensor gates."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
R = ROOT/'docs/phase-11/sensor-fresh-recording-evidence'
D = ROOT/'docs/phase-11/sensor-fresh-qualification-evidence'
ORIGINAL = ROOT/'docs/phase-11/harvest-qualification-evidence'


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


speed = module('fresh_speed_check','scripts/verify-sensor-speed.py')
height = speed.height; repair = speed.repair; base = speed.base; numeric = speed.numeric; sensor = speed.sensor
FAMILIES = height.cohorts.FAMILIES


def stopped(name):
    directory = ROOT/'docs/phase-11'/name
    # Historical manifests preserve their original acquisition path.
    manifest = json.loads((directory/'files.json').read_text())
    for path,digest in manifest.items(): assert base.sha((directory/Path(path).name).read_bytes()) == digest
    r = json.loads((directory/'report.json').read_text()); p = json.loads((directory/'plan.json').read_text())
    assert r['plan'] == p and not r['complete'] and r['errors'] and not r['cases']
    assert r['cost']['counts'] == dict(environment=0,teacher=0,replay=0)
    with zipfile.ZipFile(directory/'source.zip') as z:
        assert set(z.namelist()) == set(p['files'])
        for path,digest in p['files'].items(): assert base.sha(z.read(path)) == digest
    return r


def acquisition():
    first = stopped('sensor-fresh-recording-aborted'); second = stopped('sensor-fresh-recording-audit-aborted')
    r = base.capsule(R,current=True); p = r['plan']; cost = r['cost']
    assert len(r['cases']) == p['max_recordings'] == 26 and p['max_physical_decisions'] == 16000
    assert not r['runtime_admitted'] and r['weight_updates'] == r['physical_replays'] == 0
    assert math.isclose(p['preceding_wall_s'],first['parent_wall_s']+second['parent_wall_s'],abs_tol=1e-9)
    assert r['parent_wall_s'] <= p['parent_wall_cap_s'] == 138 and r['parent_wall_s']+p['preceding_wall_s'] <= 180
    assert cost['wall_s'] <= cost['wall_cap_s'] == 132
    assert cost['counts']['replay'] == 0 and cost['counts']['environment'] == cost['counts']['teacher'] <= 16000
    for name,key in (('sensor-fresh-recording-aborted','aborted_report_sha256'),('sensor-fresh-recording-audit-aborted','stopped_audit_report_sha256')):
        assert base.sha((ROOT/'docs/phase-11'/name/'report.json').read_bytes()) == p[key]
    original = json.loads((ORIGINAL/'fresh/report.json').read_text()); reservation = json.loads((ORIGINAL/'reservation.json').read_text())
    assert reservation['verified'] and not reservation['hits'] and not reservation['errors'] and reservation['new_policy_queries'] == 0
    assert base.sha((ORIGINAL/'reservation.json').read_bytes()) == p['reservation_sha256'] == original['plan']['reservation_sha256']
    assert base.sha((ORIGINAL/'fresh/report.json').read_bytes()) == p['original_report_sha256']
    for path,digest in reservation['audit_files'].items(): assert base.sha((ROOT/path).read_bytes()) == digest
    declaration = json.loads((ORIGINAL/'reservation-attempt-1.json').read_text())
    assert declaration['identities'] == reservation['identities'] and declaration['new_policy_queries'] == 0 and not declaration['hits']
    allowed = {base.sha((ORIGINAL/'reservation.json').read_bytes()):'original verified zero-query reservation',
        base.sha((ORIGINAL/'reservation-attempt-1.json').read_bytes()):'ADR-0085 zero-query reservation attempt'}
    for path in (ROOT/'docs/phase-11/sensor-fresh-recording-audit-aborted').rglob('*'):
        if path.is_file(): allowed[base.sha(path.read_bytes())] = 'ADR-0100 retained zero-query audit receipt '+path.name
    audit = json.loads(gzip.decompress((R/'audit.json.gz').read_bytes()))
    assert p['allowed_declarations'] == audit['allowed_declarations'] == allowed
    assert audit['verified'] and not audit['hits'] and not audit['errors'] and audit['new_policy_queries'] == audit['new_transition_queries'] == 0
    reused = 0
    for digest,entry in audit['inventory'].items():
        assert entry['locations']
        if entry['reused_reservation']:
            assert reservation['inventory'][digest]['format'] == entry['format']; reused += 1
    assert reused == audit['reused_raw_blobs'] and reused > 0
    for d in audit['declaration_locations']: assert d['sha256'] in allowed and allowed[d['sha256']] == d['reason']
    screening = json.loads((R/'screening.json').read_text()); jobs = []
    pools = dict(prospective=list(range(207418,207425)),evaluation=list(range(207425,207432)))
    assert p['pools'] == pools and len(screening['identities']) == 182
    used = {j[3] for j in original['plan']['jobs']}
    assert not used & {v for seeds in pools.values() for v in seeds}
    for split,seeds in pools.items():
        for family in FAMILIES:
            rows = [v for v in screening['identities'] if v['split']==split and v['family']==family]
            assert [v['seed'] for v in rows] == seeds
            for v in rows:
                old, = [x for x in reservation['identities'] if x['family']==family and x['seed']==v['seed']]
                for key in ('certificate','fingerprints','scenario'): assert v[key] == old[key]
            selected = next(v for v in rows if v['certificate']['supported'])
            jobs.append({k:selected[k] for k in ('split','family','seed','certificate','fingerprints')})
    assert screening['jobs'] == r['jobs'] == jobs
    decisions = queries = 0
    with zipfile.ZipFile(R/'traces.zip') as z:
        assert set(z.namelist()) == {c['trace'] for c in r['cases']}
        for job,c in zip(jobs,r['cases']):
            assert all(c[k] == v for k,v in job.items()); raw = z.read(c['trace']); assert base.sha(raw) == c['sha256']
            ep = json.loads(gzip.decompress(raw)); frames = ep['frames']; outcome = ep['outcome']
            assert ep['source'] == p['controller'] == 'learned_linear_progress_task' and ep['pattern'] is None
            assert not ep['applied_machine_commands'] and ep['action_replay_queries'] == 0 and ep['checkpoint_sha256'] == p['feedback_sha256']
            assert outcome == c['outcome'] and ep['evaluation'] == c['evaluation'] and len(frames) == outcome['decisions']+1
            assert base.sha(struct.pack('<102d',*frames[0]['state'])) == job['fingerprints']['state<f8']
            assert ep['scenario']['family'] == c['family'] and ep['scenario']['seed'] == c['seed']
            calls = 0
            for i,f in enumerate(frames):
                s = f['state']; assert len(s) == 102 and all(math.isfinite(v) for v in s)
                assert abs(sum(s[15:79])*.25*s[81]+sum(s[7:10])-s[82]) < 1e-7
                assert f['observation']['proprio'][13] == f['t_s'] == s[10]
                if i == len(frames)-1: continue
                assert f['next_state'] == frames[i+1]['state'] and len(f['action']) == 4 and all(math.isfinite(a) and abs(a)<=1 for a in f['action'])
                calls += f['supervision']['proposal_source'] == 'learned_linear_feedback' and not f['supervision']['override']
            assert calls == ep['neural_queries'] == c['neural_queries']; queries += calls; decisions += outcome['decisions']
    assert cost['counts']['environment'] == decisions
    assert base.sha((ROOT/'docs/phase-11/linear-feedback-evidence/feedback.pt').read_bytes()) == p['feedback_sha256']
    print('Fresh acquisition:',len(jobs),'recordings,',decisions,'physical decisions,',queries,'learned actuator calls; cumulative seconds',round(r['parent_wall_s']+p['preceding_wall_s'],3))
    return r


def lineage(r,recorded):
    result = {}; seen = set(); family_hashes = {f:set() for f in FAMILIES}
    with zipfile.ZipFile(R/'traces.zip') as source, zipfile.ZipFile(D/'recordings.zip') as converted:
        assert set(converted.namelist()) == {c['member'] for c in r['recordings']}
        for split in ('prospective','evaluation'):
            data = numeric.npz(D/f'{split}.npz',repair.KEYS); dataset = r['datasets'][split]; meta = dataset['episodes']; offset = skipped = 0
            cases = [c for c in r['recordings'] if c['split']==split]; jobs = [j for j in recorded['cases'] if j['split']==split]
            assert len(cases) == len(jobs) == len(meta) == 13
            for i,(case,job,e) in enumerate(zip(cases,jobs,meta)):
                raw = converted.read(case['member']); assert base.sha(raw) == case['sha256']
                h,*rows = [json.loads(line) for line in gzip.decompress(raw).splitlines()]
                assert h == case['header'] and h['recording_id'] not in seen; seen.add(h['recording_id'])
                assert h['source_case'] == dict(seed=job['seed'],family=job['family'],pattern=None)
                assert h['source_sha256'] == job['sha256'] and h['source_member'] == job['trace'] and h['source_archive'] == str((R/'traces.zip').relative_to(ROOT))
                original = source.read(job['trace']); assert base.sha(original) == job['sha256']; frames = json.loads(gzip.decompress(original))['frames']
                assert all('observation' in f for f in frames) and case['omitted_missing_terminal_observations'] == 0
                partial = int(frames[-1]['observation']['proprio'][13]-frames[-2]['observation']['proprio'][13] < .09)
                assert partial == case['omitted_partial_terminal_snapshots'] and len(rows) == len(frames)-partial
                values = [sensor.observation(row,h) for row in rows]; assert e['start'] == offset and e['id'] == i and e['seed'] == job['seed'] and e['family'] == job['family']
                for j,row in enumerate(rows):
                    packet = row['observation_packet']; assert packet['sequence'] == j and row['applied_action'] == frames[j].get('action')
                    for name in packet['channels']: assert packet['channels'][name]['values'] == frames[j]['observation'][name]
                    if j == len(rows)-1: continue
                    contiguous = .09 <= rows[j+1]['use_time_s']-row['use_time_s'] <= .11
                    if row['applied_action'] is None or not contiguous: skipped += 1; continue
                    past = j>0 and .09 <= row['use_time_s']-rows[j-1]['use_time_s'] <= .11 and rows[j-1]['applied_action'] is not None
                    expected = dict(observation=values[j],action=row['applied_action'],previous_observation=values[j-1] if past else [0]*65,
                        previous_action=rows[j-1]['applied_action'] if past else [0]*4,history_present=past,next_observation=values[j+1],recording_id=i)
                    for key,v in expected.items(): assert data[key][offset] == v,(split,i,j,key)
                    offset += 1
                assert e['stop'] == offset
            assert offset == dataset['rows'] == len(data['action']) and skipped == dataset['skipped_intervals']
            assert repair.logical(D/f'{split}.npz',meta) == dataset['logical_sha256']
            usable = [bool(x[12]==1 and x[11]<=.2+1e-9 and sum(x[40:65])>=5) for x in data['observation']]; coverage = []
            for family in FAMILIES:
                es = [e for e in meta if e['family']==family]; assert len(es) == 1; count = 0
                for x,a,y,identity,u in zip(data['observation'],data['action'],data['next_observation'],data['recording_id'],usable):
                    if identity != es[0]['id'] or not u: continue
                    digest = base.sha(struct.pack('<134d',*(x+a+y))); assert digest not in family_hashes[family]; family_hashes[family].add(digest); count += 1
                coverage.append(dict(family=family,usable_rows=count,unique_usable_rows=count,bases=[es[0]['seed']],passed=count==0 if family=='range_dropout' else count>=(60 if family=='blocked' else 20)))
            assert coverage == dataset['coverage'] and all(c['passed'] for c in coverage)
            result[split] = data,meta,usable
    return result


def verify():
    recorded = acquisition(); r = base.capsule(D,current=True); p = r['plan']
    assert not r['runtime_admitted'] and not r['privileged_inputs'] and not r['historical_failures_superseded'] and r['selection_before_acquisition']
    assert r['cost']['counts'] == dict(updates=0,physical_queries=0,policy_queries=0) and r['cost']['wall_s']<=180 and p['calibration_queries']==0
    assert p['acquisition_report_sha256'] == base.sha((R/'report.json').read_bytes())
    selection_path = ROOT/'docs/phase-11/sensor-speed-qualification-evidence/selection.json'
    selection = json.loads(selection_path.read_text())
    assert p['selection'] == recorded['plan']['selection'] == selection and p['selection_sha256'] == recorded['plan']['selection_sha256'] == base.sha(selection_path.read_bytes())
    assert selection['mode'] == 'blend50' and selection['threshold'] == .4660301626559279
    for path,key in (('sensor-temporal-evidence','checkpoint_sha256'),('sensor-repair-evidence','base_checkpoint_sha256')):
        assert base.sha((ROOT/'docs/phase-11'/path/'sensor.pt').read_bytes()) == selection[key]
    assert r['datasets'] == json.loads((D/'datasets.json').read_text())
    for split,(data,meta,usable) in lineage(r,recorded).items():
        height.temporal.check_windows(data,numeric.npz(D/f'{split}-windows.npz',('indices',))['indices'])
        pred = numeric.npz(D/f'{split}-blend50.npz',('observation','disagreement','input_usable','expected_errors'))
        geometry = numeric.npz(D/f'{split}-geometry_baseline.npz',('observation','input_usable')); persistence = numeric.npz(D/f'{split}-persistence.npz',('observation','input_usable'))
        assert pred['input_usable'] == geometry['input_usable'] == persistence['input_usable'] == usable
        for i,(x,previous,past) in enumerate(zip(data['observation'],data['previous_observation'],data['history_present'])):
            causal = max(-1.5,min(2,x[4]+(x[4]-previous[4] if past else 0)))
            assert math.isclose(pred['observation'][i][4],.5*geometry['observation'][i][4]+.5*causal,abs_tol=1e-12)
            assert pred['observation'][i][15:40] == geometry['observation'][i][15:40]
            for j in range(65): assert persistence['observation'][i][j] == x[j]+(.1 if j==13 else 0)
        mask = height.selected(pred,selection['threshold']); measured = repair.qualification(data,meta,pred,mask,persistence,geometry)
        measured['all_regimes'] = height.impairment(data,pred); repair.compare_nested(measured,r['methods'][split])
        print('Fresh sensor gate:',split,measured['gate_passed'],'accepted',sum(mask),'high-error fraction',measured['accepted']['high_mean'])
    assert r['gate_passed'] == all(v['gate_passed'] for v in r['methods'].values())
    assert r['supported_families'] == ([f['family'] for f in r['methods']['evaluation']['families'] if f['supported']] if r['gate_passed'] else [])
    for name in ('sensor-height-qualification-evidence','sensor-speed-qualification-evidence'):
        assert not json.loads((ROOT/'docs/phase-11'/name/'report.json').read_text())['gate_passed']
    return r


if __name__ == '__main__': verify()
