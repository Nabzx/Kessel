"""Hash existing evidence without treating absence of a seed reference as unused."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'training'))
from kessel_experimental.recordings import strict_json

OUTPUT = ROOT/'docs/phase-11/experimental-realism/consumed-evidence-inventory.json'
SUFFIXES = {'.json','.jsonl','.zip','.gz','.npz','.pt','.onnx','.sha256'}


def seeds(value):
    result = set()
    if isinstance(value,dict):
        for key,item in value.items():
            if key in ('seed','training_seed','scene_seed') and type(item) is int:
                result.add(item)
            if key.endswith('seeds') and isinstance(item,list):
                result.update(v for v in item if type(v) is int)
            result.update(seeds(item))
    elif isinstance(value,list):
        for item in value: result.update(seeds(item))
    return result


def inventory():
    tracked = subprocess.check_output(['git','ls-files','-z','docs/phase-11'],cwd=ROOT).decode().split('\0')
    candidates = [name for name in tracked if name and Path(name).suffix in SUFFIXES and
                  not name.startswith('docs/phase-11/experimental-realism/') and
                  name != 'docs/phase-11/realism-learning-roadmap.json']
    if len(candidates) > 2048: raise ValueError('inventory file cap exceeded')
    rows = []
    total = 0
    for name in sorted(candidates):
        path = ROOT/name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError('evidence path escaped or is a symlink')
        size = path.stat().st_size
        total += size
        if total > 1024**3 or size > 96*1024**2: raise ValueError('inventory byte cap exceeded')
        hasher = hashlib.sha256()
        with path.open('rb') as stream:
            while chunk := stream.read(1024**2): hasher.update(chunk)
        references = []
        parsed = False
        if path.suffix == '.json' and size <= 16*1024**2:
            references = sorted(seeds(strict_json(path.read_bytes())))
            parsed = True
        rows.append({'path':name,'sha256':hasher.hexdigest(),'bytes':size,
                     'prior_use':'existing_consumed_or_unresolved','json_seed_references':references,
                     'seed_reference_scan_complete_for_this_json':parsed})
    return {'kind':'existing_experiment_evidence_inventory_v1',
            'scope':'all tracked Phase 11 JSON/JSONL, archives, traces, arrays, weights and digest files, excluding this new work',
            'archive_member_scan':False,'unused_reservations_verified':0,
            'absence_of_seed_reference_proves_unused':False,
            'files':rows,'total_bytes':total,
            'inventory_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    value = inventory()
    if args.check:
        if strict_json(OUTPUT.read_bytes()) != value: raise SystemExit('Evidence inventory differs')
    else:
        OUTPUT.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(f"Evidence inventory: {len(value['files'])} files, {value['total_bytes']} bytes; zero certified unused reservations")


if __name__ == '__main__': main()
