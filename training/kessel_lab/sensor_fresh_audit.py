"""Incremental raw/container audit against an immutable zero-query reservation."""
import gzip
import io
import json
import os
from pathlib import Path
import subprocess
import zipfile

import numpy as np
import torch

from .reserve_harvest import inspect, MAX_BYTES
from .runtime import ROOT
from .study_tools import sha

SUFFIXES = ('.jsonl.gz', '.json.gz', '.jsonl', '.json', '.pt', '.npz', '.zip')


class Audit:
    def __init__(self, reservation, identities, budget):
        self.baseline = reservation['inventory']; self.budget = budget
        self.seeds = {r['seed'] for r in identities}
        self.fingerprints = {v for r in identities for v in r['fingerprints'].values()}
        self.first = {float(np.float32(r['first_pile_cell'])) for r in identities}
        self.inventory = {}; self.hits = []; self.errors = []; self.reused = 0

    def scan(self, raw, name, location):
        self.budget.check()
        if len(raw) > MAX_BYTES: raise ValueError('raw input exceeds 256 MiB')
        digest = sha(raw); fmt = next(s for s in SUFFIXES if name.endswith(s))
        if digest in self.inventory:
            self.inventory[digest]['locations'].append(location); return
        reused = digest in self.baseline and self.baseline[digest]['format'] == fmt
        self.inventory[digest] = dict(format=fmt, locations=[location], reused_reservation=reused)
        if reused:
            self.reused += 1; return
        if name.endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for m in z.infolist():
                    self.budget.check()
                    if not m.filename.endswith(SUFFIXES): continue
                    if m.file_size > MAX_BYTES: raise ValueError('ZIP member exceeds 256 MiB')
                    self.scan(z.read(m), m.filename, location+':'+m.filename)
            return
        if name.endswith('.gz'):
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream: data = stream.read(MAX_BYTES+1)
        else: data = raw
        if len(data) > MAX_BYTES: raise ValueError('decoded input exceeds 256 MiB')
        if name.endswith(('.pt', '.npz')) and zipfile.is_zipfile(io.BytesIO(data)):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(m.file_size for m in z.infolist()) > MAX_BYTES: raise ValueError('numerical container exceeds 256 MiB')
        if name.endswith('.pt'): value = torch.load(io.BytesIO(data), map_location='cpu', weights_only=True)
        elif name.endswith('.npz'):
            with np.load(io.BytesIO(data), allow_pickle=False) as a: value = {k:a[k] for k in a.files}
        elif name.endswith(('.jsonl', '.jsonl.gz')): value = [json.loads(line) for line in data.splitlines() if line.strip()]
        else: value = json.loads(data)
        found = inspect(value, self.seeds, self.fingerprints, self.first)
        if found: self.hits.append(dict(location=location, hits=found))

    def attempt(self, raw, name, location):
        try: self.scan(raw, name, location)
        except (TimeoutError, MemoryError): raise
        except Exception as e: self.errors.append(dict(location=location, error=type(e).__name__+': '+str(e)))


def audit(reservation, identities, budget, output, allowed_declarations):
    scanner = Audit(reservation, identities, budget)
    listing = subprocess.check_output(['git','rev-list','--objects','--all','--','data','docs/phase-11','training'], cwd=ROOT, text=True)
    proc = subprocess.Popen(['git','cat-file','--batch'], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    declarations = []
    def scan(raw, name, location):
        digest = sha(raw)
        if digest in allowed_declarations:
            declarations.append(dict(location=location,sha256=digest,reason=allowed_declarations[digest])); return
        scanner.attempt(raw, name, location)
    try:
        for line in listing.splitlines():
            parts = line.split(' ',1)
            if len(parts) != 2 or not parts[1].endswith(SUFFIXES): continue
            budget.check(); oid,name = parts
            proc.stdin.write((oid+'\n').encode()); proc.stdin.flush()
            head = proc.stdout.readline().decode().split()
            if len(head) != 3 or head[1] != 'blob': raise ValueError('unreadable Git blob')
            size = int(head[2])
            if size > MAX_BYTES: raise ValueError('historical blob exceeds 256 MiB')
            raw = proc.stdout.read(size)
            if len(raw) != size or proc.stdout.read(1) != b'\n': raise ValueError('short Git read')
            scan(raw, name, 'git:'+oid+':'+name)
        for folder in ('data', 'docs/phase-11', 'training', '.local'):
            for base,dirs,names in os.walk(ROOT/folder):
                dirs[:] = [d for d in dirs if d not in ('.git','.venv','__pycache__') and Path(base)/d not in (output, ROOT/'.local/harvest-reservation-work')]
                for name in names:
                    if not name.endswith(SUFFIXES): continue
                    budget.check(); path = Path(base)/name
                    if path.is_relative_to(output): continue
                    if path.stat().st_size > MAX_BYTES: raise ValueError('local input exceeds 256 MiB')
                    scan(path.read_bytes(), name, path.relative_to(ROOT).as_posix())
    finally:
        proc.stdin.close(); proc.stdout.close(); proc.wait(timeout=3)
    return dict(verified=not scanner.hits and not scanner.errors, inventory=scanner.inventory,
        reused_raw_blobs=scanner.reused, hits=scanner.hits, errors=scanner.errors,
        declaration_locations=declarations, allowed_declarations=allowed_declarations,
        history_listing_sha256=sha(listing.encode()), new_policy_queries=0, new_transition_queries=0,
        scope='immutable original audit plus every other available Git/current raw blob; not unretained external work')
