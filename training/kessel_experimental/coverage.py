"""Versioned perturbation cells and honest outcome denominators."""

from collections import Counter

from .contracts import number

AXES = {'friction':('1',0.05,1.5),'grade_rad':('rad',-0.3,0.3),
        'sensor_noise':('scale',0,4),'dropout':('probability',0,1),
        'occlusion':('probability',0,1),'load_bias_fraction':('fraction',0,0.25),
        'pile_resistance_n_m':('N/m',0,50000)}


def validate_cell(cell):
    if set(cell) != {'id','family','severity','feasibility','perturbations'}:
        raise ValueError('versioned scenario cell fields required')
    if not isinstance(cell['id'],str) or not cell['id'] or not isinstance(cell['family'],str) or not cell['family']:
        raise ValueError('scenario identity/family required')
    if cell['severity'] not in ('nominal','mild','severe') or cell['feasibility'] not in ('unknown','expected_feasible','expected_infeasible'):
        raise ValueError('severity and conditional feasibility labels required')
    if not isinstance(cell['perturbations'],dict) or not cell['perturbations'].keys() <= AXES.keys():
        raise ValueError('unsupported perturbation combination')
    for key,item in cell['perturbations'].items():
        unit,low,high = AXES[key]
        if set(item) != {'value','unit'} or item['unit'] != unit or not low <= number(item['value']) <= high:
            raise ValueError('perturbation unit or supported range differs')
    # Full packet absence plus a geometry-occlusion experiment cannot isolate
    # occlusion response. Keep that factorial cell explicitly unsupported.
    if cell['perturbations'].get('dropout',{}).get('value') == 1 and cell['perturbations'].get('occlusion',{}).get('value',0)>0:
        raise ValueError('complete dropout plus occlusion is an unsupported comparison')
    return cell


def outcome_category(row):
    if row.get('incomplete') or row.get('passed') is None: return 'incomplete'
    if row.get('infeasible'): return 'infeasible'
    if row.get('collision'): return 'collision'
    if row.get('criterion') == 'accepted_refusal': return 'refused'
    if row.get('criterion') == 'stop': return 'stopped'
    if row.get('success'): return 'delivered'
    if row.get('truncated'): return 'truncated'
    return 'failed'


def scorecards(rows,cells):
    ids = [validate_cell(c)['id'] for c in cells]
    if len(set(ids)) != len(ids): raise ValueError('duplicate scenario cell')
    seen = set(); groups = {}
    for row in rows:
        if row['id'] in seen or row['cell'] not in ids: raise ValueError('duplicate result or unsupported cell')
        seen.add(row['id'])
        group = groups.setdefault(row['family'],dict(episodes=0,outcomes=Counter(),delivered_kg=[],
            effort_proxy_j=[],prediction_comparisons=0,accepted_comparisons=0,high_errors=0))
        group['episodes'] += 1; group['outcomes'][outcome_category(row)] += 1
        group['delivered_kg'].append(number(row['delivered_kg']))
        if row.get('effort_proxy_j') is not None: group['effort_proxy_j'].append(number(row['effort_proxy_j']))
        for key in ('prediction_comparisons','accepted_comparisons','high_errors'):
            value = row.get(key,0)
            if type(value) is not int or value < 0: raise ValueError('integer prediction denominators required')
            group[key] += value
        if row.get('high_errors',0)>row.get('accepted_comparisons',0) or row.get('accepted_comparisons',0)>row.get('prediction_comparisons',0):
            raise ValueError('prediction subset denominators differ')
    from .scoring import summary
    for group in groups.values():
        group['outcomes'] = dict(group['outcomes'])
        group['delivered_kg'] = summary(group['delivered_kg'])
        group['effort_proxy_j'] = summary(group['effort_proxy_j'])
        n = group['accepted_comparisons']
        group['accepted_high_error_fraction'] = group['high_errors']/n if n else None
    return dict(families=groups,missing_cells=[i for i in ids if not any(r['cell']==i for r in rows)],
        worst_accepted_error_family=max((k for k in groups if groups[k]['accepted_comparisons']),
            key=lambda k:groups[k]['accepted_high_error_fraction'],default=None),
        episode_denominator=len(rows),unit='descriptive episodes; paired forecast arms are correlated')
