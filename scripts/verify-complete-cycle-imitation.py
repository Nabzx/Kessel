"""Check saved complete-cycle imitation evidence without fitting or rollouts."""

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'training'))
from kessel_experimental.qualification import validate_plan

OUT = ROOT / 'docs/phase-11/experimental-realism/cycle-imitation'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    path = OUT / name
    require(Path(name).name == name and not path.is_symlink(), 'unsafe evidence path')
    require(path.stat().st_size <= 16 * 1024**2, 'evidence read cap')
    if name.endswith('.gz'):
        with gzip.GzipFile(path) as stream:
            raw = stream.read(16 * 1024**2 + 1)
        require(len(raw) <= 16 * 1024**2, 'decoded trace cap')
        return json.loads(raw)
    return json.loads(path.read_bytes())


def rank(case):
    return (int(case['success']), case['delivered_kg'], -int(case['collision']),
            -case['spilled_kg'], -case['cycle_s'] if case['success'] else 0)


def case_trace(case, learner):
    trace = read(case['trace'])
    require(hashlib.sha256((OUT / case['trace']).read_bytes()).hexdigest() == case['trace_sha256'], 'case digest differs')
    for key, value in case.items():
        if key in trace and key != 'frames':
            require(trace[key] == value, 'case summary changed: ' + key)
    require(1 <= len(trace['frames']) == case['decisions'] <= 600, 'shortened or oversized case')
    require(trace['frames'][0]['state'][7:10] == [0,0,0], 'prepared start replaced full task')
    require(case['scene']['max_steps'] == 600 and case['scene']['randomise'] is True, 'evaluation task weakened')
    require(not any(f['terminated'] or f['truncated'] for f in trace['frames'][:-1]), 'trajectory crossed a terminal boundary')
    require(trace['frames'][-1]['terminated'] or trace['frames'][-1]['truncated'], 'trajectory stopped early')
    if learner:
        require(case['learner_only'] is True and case['teacher_queries'] == 0, 'teacher entered evaluation')
        require(case['controller'] == 'observed_recurrent_imitation', 'learner method changed')
    for frame in trace['frames']:
        require(len(frame['action']) == 4 and all(math.isfinite(a) and abs(a) <= 1 for a in frame['action']), 'invalid action')
    for a, b in zip(trace['frames'], trace['frames'][1:]):
        require(a['next_state'] == b['state'] and a['next_observation'] == b['observation'], 'trace discontinuity')
    require(case['success'] == (case['reason'] == 'success'), 'terminal success changed')
    if case['success']:
        require(case['delivered_kg'] >= 2000 and not case['collision'], 'partial delivery became success')
    return trace


def verify():
    plan = read('plan.json')
    checked = validate_plan(plan, ROOT)
    report, audit, parent = read('report.json'), read('data-audit.json'), read('parent-status.json')
    manifest = read('files.json')
    actual = {p.name for p in OUT.iterdir() if p.is_file() and p.name not in ('README.md', 'files.json')}
    require(set(manifest) == actual, 'evidence file omitted or added')
    for name, digest in manifest.items():
        require(Path(name).name == name and hashlib.sha256((OUT/name).read_bytes()).hexdigest() == digest, 'artifact hash differs')
    require(sum((OUT/n).stat().st_size for n in actual | {'files.json'}) <= plan['budget']['evidence_bytes'], 'retained evidence cap')
    require(report['complete'] is True and report['plan_sha256'] == checked['plan_sha256'], 'incomplete or changed plan')
    require(report['admitted'] is False and report['field_validation'] is False and report['broader_qualification'] is False, 'unsupported admission')
    require(parent['complete'] and parent['returncode'] == 0 and parent['parent_wall_s'] <= parent['deadline_s'] == 195, 'parent deadline/completion')
    for key, value in report['cost'].items():
        require(0 <= value <= plan['budget'][key], 'resource cap: ' + key)
    require(report['cost']['cpu_threads'] == 1, 'CPU thread count')
    require(len(audit['episodes']) == 32 and audit['teacher_rows'] == 12077 and audit['successful_deliveries'] == 31, 'historical failures omitted')
    require(audit['current_teacher_queries'] == 0 and all(e['phase_feature_count'] == 0 for e in audit['episodes']), 'privileged input or new historical query')
    require(report['data_audit_sha256'] == hashlib.sha256((OUT/'data-audit.json').read_bytes()).hexdigest(), 'audit binding')
    require(audit['reservation']['external_history_verified'] is False, 'unverified external freshness claim')
    datasets = plan['datasets']
    require({r['seed'] for r in datasets['train']} == set(range(19000,19032)) | {7,19,43}, 'training allocation changed')
    require([r['seed'] for r in datasets['validation']] == [9000139] and [r['seed'] for r in datasets['test']] == [9000161,9000181], 'evaluation allocation changed')
    reference = report['reference_validation']
    case_trace(reference, False)
    require(reference['seed'] == 9000139 and report['reference_policy_queries'] == reference['decisions'], 'reference cost/allocation')
    decisions = reference['decisions']
    rows = report['initial_teacher_forced']['rows'] + report['previous_four_update_teacher_forced']['rows']
    queries = updates = 0
    require(rows == 24154 and len(report['rounds']) == 4, 'audit/round allocation')
    archive = {e['member']: e for e in audit['episodes']}
    for index, result in enumerate(report['rounds']):
        require(result['round'] == index and result['updates'] == [96,48,48,48][index] == len(result['curve']), 'missing updates')
        collection = result['collection']
        if index:
            trace = read(collection['trace'])
            require(hashlib.sha256((OUT/collection['trace']).read_bytes()).hexdigest() == collection['sha256'], 'collection digest')
            require(all(trace[k] == v for k,v in collection.items() if k in trace and k != 'frames'), 'collection summary changed')
            require(trace['seed'] == [7,19,43][index-1] and trace['beta'] == [.75,.25,0][index-1], 'collection schedule')
            require(trace['learner_only'] is False and len(trace['frames']) == trace['decisions'] == trace['teacher_queries'] <= 600, 'teacher collection mislabelled')
            require(sum(f['teacher_applied'] for f in trace['frames']) == trace['teacher_applied_decisions'], 'teacher applied count')
            for frame in trace['frames']:
                require(len(frame['observed_features']) == 65, 'phase or hidden state input')
                require(len(frame['teacher_label']) == len(frame['applied_action']) == 4, 'action alignment')
                if frame['teacher_applied']:
                    require(frame['teacher_label'] == frame['applied_action'], 'applied teacher label differs')
            decisions += trace['decisions']; rows += trace['decisions']; queries += trace['teacher_queries']
        else:
            require(collection is None, 'unexpected initial collection')
        for step, curve in enumerate(result['curve']):
            require(curve['update'] == step and len(curve['training_members']) == 2 and math.isfinite(curve['loss']), 'curve omitted or invalid')
            members = curve['training_members']
            require(all(m['partition'] == 'train' for m in members), 'evaluation data entered fit')
            require(sum('member' in m for m in members) == (1 if index else 2), 'rehearsal schedule')
            for member in members:
                if 'member' in member:
                    require(member['source_sha256'] == archive[member['member']]['sha256'], 'archived sample changed')
                else:
                    require(member['seed'] in [7,19,43][:index], 'future or evaluation collection sampled')
            rows += curve['rows']; updates += 1
        case = result['validation']; case_trace(case, True)
        require(case['seed'] == 9000139, 'validation seed changed')
        decisions += case['decisions']; rows += case['decisions']
    selected = max(report['rounds'], key=lambda r: (*rank(r['validation']), -r['round']))
    selection = read('selection.json')
    require(selection == report['selection'] and selection['round'] == selected['round'] and selection['checkpoint_sha256'] == selected['checkpoint_sha256'], 'selection changed after evaluation')
    require(hashlib.sha256((OUT/selection['checkpoint']).read_bytes()).hexdigest() == selection['checkpoint_sha256'], 'selected weights changed')
    passed = bool(reference['success'] and selected['validation']['success'] and not selected['validation']['collision'])
    require(selection['validation_passed'] == passed and selection['teacher_queries_at_evaluation'] == 0, 'validation gate changed')
    events = report['events']
    require([e['index'] for e in events] == list(range(len(events))), 'event sequence changed')
    freeze = next(e['index'] for e in events if e['kind'] == 'selection_frozen')
    require(sum(e['kind'] == 'selection_frozen' for e in events) == 1 and sum(e['kind'] == 'validation' for e in events) == 4, 'selection/validation event count')
    require(all(e['index'] > freeze for e in events if e['kind'] == 'final_started'), 'final queried before selection')
    finals = report['final_cases']
    require([c['seed'] for c in finals] == ([9000161,9000181] if passed else []), 'conditional final cases replaced')
    require([e['seed'] for e in events if e['kind'] == 'final_started'] == [c['seed'] for c in finals], 'unreported final query')
    for case in finals:
        case_trace(case, True)
        require(case['independent_replay'] is True, 'final physical replay differs')
        decisions += 2 * case['decisions']; rows += case['decisions']
    require(report['nominal_cycle_demonstrated'] == bool(passed and finals and all(c['success'] and not c['collision'] for c in finals)), 'unsupported learned cycle claim')
    require(report['final_status'] == ('queried_after_validation_gate' if passed else 'withheld_unneeded_final_cases_remain_unused'), 'final unused status changed')
    require(report['cost']['decisions'] == decisions and report['cost']['model_rows'] == rows and report['cost']['updates'] == updates == 240, 'operation accounting differs')
    require(report['new_teacher_queries'] == report['cost']['teacher_queries'] == queries, 'teacher cost omitted')
    print('Complete-cycle imitation: source/data bindings, all four fits, conditional final gate and exact operation costs verified')


if __name__ == '__main__':
    verify()
