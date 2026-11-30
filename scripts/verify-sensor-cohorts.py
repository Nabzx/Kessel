"""Independently verify fixed recording identities, causal pairs and unique coverage."""
import gzip
import importlib.util
import json
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"docs/phase-11/sensor-recording-cohort-evidence"


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


repair = module("repair_check","scripts/verify-sensor-repair.py")
base = repair.base; numeric = repair.numeric; sensor = repair.sensor; KEYS = repair.KEYS
FAMILIES = ('nominal','low','ridge','rubble','steep','receiver_far','receiver_left','start_offset','low_grip','high_resistance','range_dropout','range_impaired','blocked')


def verify():
    r = base.capsule(D,current=True); p = r["plan"]
    assert r["cost"]["counts"] == {"updates":0,"physical_queries":0,"policy_queries":0,"prediction_queries":0} and r["cost"]["wall_s"] <= 90
    assert p["historical_not_globally_fresh"] and not p["field_recordings"] and not r["runtime_admitted"]
    for path,digest in p["inputs"].items(): assert base.sha((ROOT/path).read_bytes()) == digest
    assert sum((ROOT/n).stat().st_size for n in json.loads((D/"files.json").read_text())) <= 32*1024**2
    used_bases = set(); used_traces = set()
    for n in ('sensor-forecast-v2-evidence','sensor-repair-evidence','sensor-temporal-evidence','sensor-temporal-completion-evidence'):
        old = json.loads((ROOT/'docs/phase-11'/n/'report.json').read_text())
        for d in old.get('datasets',{}).values(): used_bases.update(e['seed'] for e in d['episodes'])
        used_traces.update(c['header']['source_sha256'] for c in old.get('recordings',[]))
    assert sorted(used_bases) == p['consumed_bases']
    seen_ids = set(); seen_traces = set(); split_bases = set(); output = {}
    with zipfile.ZipFile(D/'recordings.zip') as converted:
        assert set(converted.namelist()) == {c['member'] for c in r['recordings']}
        for split,expected_count in (('validation',17),('evaluation',30)):
            jobs = p['jobs'][split]; cases = [c for c in r['recordings'] if c['split'] == split]
            meta = r['datasets'][split]['episodes']; data = numeric.npz(D/f'{split}.npz',KEYS)
            assert len(jobs) == len(cases) == len(meta) == expected_count
            bases = {j['seed'] for j in jobs}; assert not bases&(used_bases|split_bases); split_bases |= bases
            expected_bases = ({19024}|set(range(206200,206204))) if split == 'validation' else ({19010,19011}|set(range(206204,206208)))
            assert bases == expected_bases
            offset = skipped = 0
            for index,(job,case,e) in enumerate(zip(jobs,cases,meta)):
                assert job['family'] in FAMILIES and job['sha256'] not in used_traces|seen_traces; seen_traces.add(job['sha256'])
                raw = converted.read(case['member']); assert base.sha(raw) == case['sha256']
                h,*rows = [json.loads(v) for v in gzip.decompress(raw).splitlines()]
                assert h == case['header'] and h['source_kind'] == 'recorded_synthetic'
                assert h['source_member'] == job['trace'] and h['source_archive'] == job['archive'] and h['source_sha256'] == job['sha256']
                assert h['source_case']['seed'] == job['seed'] == e['seed'] and h['source_case']['family'] == job['family'] == e['family']
                assert h['recording_id'] not in seen_ids; seen_ids.add(h['recording_id'])
                with zipfile.ZipFile(ROOT/job['archive']) as original: source_raw = original.read(job['trace'])
                assert base.sha(source_raw) == job['sha256']
                frames = json.loads(gzip.decompress(source_raw))['frames']
                missing = int('observation' not in frames[-1])
                if missing: assert 'action' not in frames[-1]; frames = frames[:-1]
                assert all('observation' in f for f in frames) and missing == case['omitted_missing_terminal_observations']
                partial = int(len(frames)>2 and frames[-1]['observation']['proprio'][13]-frames[-2]['observation']['proprio'][13] < .09)
                assert partial == case['omitted_partial_terminal_snapshots'] and len(rows) == len(frames)-partial
                values = [sensor.observation(row,h) for row in rows]
                assert e['start'] == offset and e['id'] == index and e['recording_id'] == h['recording_id']
                for i,row in enumerate(rows):
                    packet = row['observation_packet']; assert packet['sequence'] == i and row['applied_action'] == frames[i].get('action')
                    assert all(packet['channels'][n]['values'] == frames[i]['observation'][n] for n in packet['channels'])
                    if i == len(rows)-1: continue
                    contiguous = .09 <= rows[i+1]['use_time_s']-row['use_time_s'] <= .11
                    if row['applied_action'] is None or not contiguous: skipped += 1; continue
                    past = i>0 and .09 <= row['use_time_s']-rows[i-1]['use_time_s'] <= .11 and rows[i-1]['applied_action'] is not None
                    expected = dict(observation=values[i],action=row['applied_action'],previous_observation=values[i-1] if past else [0]*65,
                        previous_action=rows[i-1]['applied_action'] if past else [0]*4,history_present=past,next_observation=values[i+1],recording_id=index)
                    for key,value in expected.items(): assert data[key][offset] == value,(split,index,i,key)
                    offset += 1
                assert e['stop'] == offset
            info = r['datasets'][split]
            assert offset == len(data['action']) == info['rows'] and skipped == info['skipped_intervals']
            assert repair.logical(D/f'{split}.npz',meta) == info['logical_sha256']
            usable = [bool(x[12] == 1 and x[11] <= .2+1e-9 and sum(x[40:65])>=5) for x in data['observation']]
            family_rows = []
            for family in FAMILIES:
                selected = [e for e in meta if e['family'] == family]; ids = {e['id'] for e in selected}; hashes = set(); count = 0
                for x,a,y,i,u in zip(data['observation'],data['action'],data['next_observation'],data['recording_id'],usable):
                    if i not in ids or not u: continue
                    digest = base.sha(struct.pack('<134d',*(x+a+y))); assert digest not in hashes,(split,family)
                    hashes.add(digest); count += 1
                minimum = 60 if family == 'blocked' else 20; bases = sorted({e['seed'] for e in selected})
                passed = count == 0 if family == 'range_dropout' else count >= minimum
                if family == 'blocked': passed &= len(bases)>=4
                family_rows.append(dict(family=family,recordings=len(selected),bases=bases,usable_rows=count,unique_usable_rows=len(hashes),
                    minimum=0 if family=='range_dropout' else minimum,supported=family!='range_dropout',passed=bool(passed)))
            expected = dict(families=family_rows,duplicates=[],passed=all(f['passed'] for f in family_rows))
            assert expected == r['coverage'][split] and expected['passed']
            output[split] = (data,meta)
    print('Recording cohorts: 17/30 disjoint historical episodes; blocked unique usable coverage 153/71; zero model queries')
    return r,output


if __name__ == '__main__': verify()
