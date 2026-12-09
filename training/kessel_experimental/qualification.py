"""Reject leakage, undocumented studies and misleading frame-level uncertainty."""

import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import random
import re
import statistics

from .contracts import number

SHA = re.compile(r'^[0-9a-f]{64}$')


def sha256(value):
    if not isinstance(value,str) or not SHA.fullmatch(value):
        raise ValueError('SHA-256 identity required')
    return value


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def validate_splits(partitions, *, consumed_sha256=(), verified_unused_sha256=(), diagnostic_reuse=False):
    """Reservations are trusted caller-supplied verified identities, not inferred.

    An unrecognised hash is unresolved, never automatically unused. This helper
    validates an explicit reservation registry; it does not produce that registry.
    """
    if not isinstance(partitions,dict) or set(partitions) != {'train','validation','test'}:
        raise ValueError('three explicit dataset partitions required')
    if type(diagnostic_reuse) is not bool: raise ValueError('diagnostic reuse must be boolean')
    consumed = {sha256(v) for v in consumed_sha256}
    unused = {sha256(v) for v in verified_unused_sha256}
    if consumed & unused: raise ValueError('consumed evidence cannot be reserved unused')
    owners = {key:{} for key in ('trajectory_id','scenario_id','seed','source_sha256')}
    total = 0
    for partition,records in partitions.items():
        if not isinstance(records,list) or not 1 <= len(records) <= 10000:
            raise ValueError('each partition needs bounded complete trajectory records')
        local_ids = set()
        for record in records:
            if set(record) != {'trajectory_id','scenario_id','seed','source_sha256','prior_use'}:
                raise ValueError('trajectory provenance fields differ')
            if type(record['seed']) is not int or record['seed'] < 0:
                raise ValueError('non-negative integer seed required')
            if any(not isinstance(record[k],str) or not record[k].strip() for k in ('trajectory_id','scenario_id')):
                raise ValueError('non-empty trajectory and scenario identities required')
            source = sha256(record['source_sha256'])
            if record['prior_use'] not in ('consumed','unresolved','verified_unused'):
                raise ValueError('explicit prior-use state required')
            if source in consumed and record['prior_use'] != 'consumed':
                raise ValueError('renamed consumed evidence cannot become untouched')
            if record['prior_use'] == 'verified_unused' and source not in unused:
                raise ValueError('missing independently verified unused reservation')
            if partition != 'train' and not diagnostic_reuse and (
                record['prior_use'] != 'verified_unused' or source not in unused):
                raise ValueError('fresh evaluation requires verified unused identities')
            if record['trajectory_id'] in local_ids:
                raise ValueError('duplicate trajectory within partition')
            local_ids.add(record['trajectory_id'])
            for key in owners:
                value = record[key]
                if value in owners[key] and owners[key][value] != partition:
                    raise ValueError(f'{key} leaks across whole-trajectory partitions')
                owners[key][value] = partition
            total += 1
    return {'trajectories':total,'diagnostic_reuse':diagnostic_reuse,
            'manifest_sha256':canonical_digest(partitions),
            'counts':{k:len(v) for k,v in partitions.items()}}


def verify_sources(sources, root):
    if not isinstance(sources,dict) or not 1 <= len(sources) <= 256:
        raise ValueError('bounded source closure required')
    root = Path(root).resolve()
    for name,expected in sources.items():
        sha256(expected)
        if not isinstance(name,str): raise ValueError('relative source path required')
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name or not path.parts:
            raise ValueError('source must stay inside repository')
        target = root/name
        if not target.resolve().is_relative_to(root) or any(p.is_symlink() for p in (target,*target.parents)):
            raise ValueError('source path escaped or uses a symlink')
        if not target.is_file() or target.stat().st_size > 96*1024**2:
            raise ValueError('source file missing or exceeds cap')
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ValueError('source or checkpoint hash differs')
    return True


def validate_plan(plan, root, *, consumed_sha256=(), verified_unused_sha256=()):
    fields = {'schema','method','sources','datasets','budget','hyperparameters','metrics',
              'selection_rule','abort_behaviour','diagnostic_reuse'}
    if not isinstance(plan,dict) or set(plan) != fields or plan['schema'] != 'experimental-study-1':
        raise ValueError('complete versioned pre-registration required')
    for key in ('method','selection_rule','abort_behaviour'):
        if not isinstance(plan[key],str) or not plan[key].strip(): raise ValueError('empty study rule')
    if plan['abort_behaviour'] != 'stop_and_retain_incomplete_without_replacement':
        raise ValueError('budget abort cannot replace cases or hide incomplete runs')
    if not isinstance(plan['metrics'],list) or not plan['metrics'] or any(
        not isinstance(v,str) or not v.strip() for v in plan['metrics']):
        raise ValueError('explicit outcome metrics required')
    if not isinstance(plan['hyperparameters'],dict) or not plan['hyperparameters']:
        raise ValueError('frozen hyperparameters required')
    # Canonicalisation rejects NaN/Infinity anywhere in the plan before execution.
    fingerprint = canonical_digest(plan)
    caps = {'decisions':32768,'updates':256,'model_rows':300000,'teacher_queries':100000,
            'wall_s':180,'evidence_bytes':96*1024**2,'cpu_threads':1}
    budget = plan['budget']
    if not isinstance(budget,dict) or set(budget) != set(caps): raise ValueError('all resource caps required')
    for key,limit in caps.items():
        value = budget[key]
        if type(value) is not int or not 0 <= value <= limit: raise ValueError('resource budget exceeds bounded protocol')
    if budget['cpu_threads'] != 1 or budget['wall_s'] < 1 or budget['evidence_bytes'] < 1:
        raise ValueError('one CPU thread and positive wall/evidence caps required')
    split = validate_splits(plan['datasets'],consumed_sha256=consumed_sha256,
        verified_unused_sha256=verified_unused_sha256,diagnostic_reuse=plan['diagnostic_reuse'])
    verify_sources(plan['sources'],root)
    return {'plan_sha256':fingerprint,'partitions':split,'executable_by_this_validator':False}


def wilson(successes,total,z=1.959963984540054):
    if type(successes) is not int or type(total) is not int or not 0 <= successes <= total:
        raise ValueError('integer episode counts required')
    if number(z) <= 0: raise ValueError('positive interval z required')
    if not total: return {'successes':0,'episodes':0,'rate':None,'interval':None}
    p = successes/total
    centre = (p+z*z/(2*total))/(1+z*z/total)
    half = z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/(1+z*z/total)
    return {'successes':successes,'episodes':total,'rate':p,
            'interval':[max(0,centre-half),min(1,centre+half)],
            'assumption':'independent episodes; cluster by training seed separately when needed'}


def paired_bootstrap(reference,candidate,*,seed=7,resamples=2000,confidence=0.95):
    """Each mapping key is an independent episode or seed, never a frame index."""
    if not isinstance(reference,dict) or not isinstance(candidate,dict) or reference.keys() != candidate.keys():
        raise ValueError('identical unique pair identities required')
    if not 0 <= len(reference) <= 10000 or type(seed) is not int:
        raise ValueError('bounded independent pair units required')
    if type(resamples) is not int or not 100 <= resamples <= 10000 or len(reference)*resamples > 1000000:
        raise ValueError('bootstrap work cap exceeded')
    if not 0 < number(confidence) < 1: raise ValueError('invalid confidence')
    keys = sorted(reference)
    delta = [number(candidate[k])-number(reference[k]) for k in keys]
    if len(delta) < 2:
        return {'pairs':len(delta),'mean_candidate_minus_reference':delta[0] if delta else None,
                'percentile_interval':None,'reason':'fewer than two independent pairs'}
    rng = random.Random(seed)
    means = sorted(math.fsum(rng.choice(delta) for _ in delta)/len(delta) for _ in range(resamples))
    def q(p):
        at = (len(means)-1)*p; i = int(at)
        return means[i]+(means[min(i+1,len(means)-1)]-means[i])*(at-i)
    alpha = (1-confidence)/2
    return {'pairs':len(delta),'mean_candidate_minus_reference':statistics.mean(delta),
            'percentile_interval':[q(alpha),q(1-alpha)],'confidence':confidence,
            'resamples':resamples,'resampling_seed':seed,
            'unit':'caller-declared independent episode or seed; no automatic independence claim'}
