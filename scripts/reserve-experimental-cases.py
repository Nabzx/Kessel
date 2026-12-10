"""Reserve seeds only after a bounded, read-only scan of available evidence."""

import argparse
import ast
import gzip
import hashlib
import io
import json
from pathlib import Path
import pickletools
import re
import struct
import subprocess
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
LIMIT=4*1024**3


def scan(seeds,baseline,shard=0,shards=1):
    started=time.monotonic();decoded=0;members=0;hits=[];files=[];seen={};aliases=[]
    patterns={seed:[str(seed).encode(),*[struct.pack(order+kind,seed if kind in ('i','q') else float(seed))
        for order in ('<','>') for kind in ('i','q','d','f')]] for seed in seeds}
    tokens={seed:re.compile(rb'(?<![0-9.eE])(?:'+str(seed).encode()+b'|'+format(seed,'_').encode()+rb')(?![0-9])') for seed in seeds}
    def inspect(name,raw,depth=0):
        nonlocal decoded,members
        decoded+=len(raw);members+=1
        if decoded>LIMIT or members>100000 or time.monotonic()-started>90:
            raise RuntimeError(f'reservation scan incomplete: decoded={decoded}, members={members}, wall={time.monotonic()-started:.3f}, path={name}')
        if depth>4:raise RuntimeError('reservation scan incomplete: nested archive depth')
        identity=hashlib.sha256(raw).hexdigest()
        if identity in seen:
            aliases.append(dict(path=name,identical_to=seen[identity],sha256=identity));return
        seen[identity]=name
        suffix=Path(name).suffix
        container=(suffix in ('.zip','.npz','.pt') and raw.startswith(b'PK')) or suffix=='.gz'
        text=suffix in ('.json','.jsonl','.py','.md','.txt') or name.endswith('[unicode]')
        # Compressed bytes are not decoded seed metadata. Examine every member,
        # name and archive comment instead. Textual numbers use text encodings;
        # binary arrays retain both-endian integer/float searches.
        for seed,needles in patterns.items():
            matched=False if container else (bool(tokens[seed].search(raw)) if text and any(n in raw for n in (needles[0],format(seed,'_').encode()))
                     else False if text else any(needle in raw for needle in needles))
            if str(seed) in name or (not container and matched):
                hits.append(dict(seed=seed,path=name))
        if suffix=='.npy' and raw.startswith(b'\x93NUMPY'):
            width=2 if raw[6]==1 else 4;start=8+width
            size=int.from_bytes(raw[8:start],'little')
            header=ast.literal_eval(raw[start:start+size].decode('latin1'))
            dtype=header['descr']
            if isinstance(dtype,str) and 'U' in dtype:
                plain=raw[start+size:].decode('utf-32-be' if dtype.startswith('>') else 'utf-32-le')
                inspect(name+'[unicode]',plain.encode(),depth+1)
            elif isinstance(dtype,str) and 'O' in dtype:
                inspect(name+'.pkl',raw[start+size:],depth+1)
        if suffix in ('.zip','.npz','.pt') and raw.startswith(b'PK'):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.comment:inspect(name+'[archive-comment]',z.comment,depth+1)
                for info in z.infolist():
                    if info.file_size>96*1024**2:raise RuntimeError('reservation scan incomplete: large archive member')
                    if not info.is_dir():inspect(name+'!'+info.filename,z.read(info),depth+1)
        elif suffix=='.gz':
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:plain=stream.read(96*1024**2+1)
            if len(plain)>96*1024**2:raise RuntimeError('reservation scan incomplete: gzip cap')
            inspect(name[:-3],plain,depth+1)
        elif name.endswith('.pkl'):
            try:
                for _,argument,_ in pickletools.genops(raw):
                    if type(argument) in (int,float) and argument in seeds:hits.append(dict(seed=argument,path=name+'[pickle opcode]'))
            except (ValueError,UnicodeError):raise RuntimeError('reservation scan incomplete: unreadable pickle metadata')
    tree=subprocess.check_output(['git','ls-tree','-r','-z',baseline,'docs/phase-11','training'],cwd=ROOT)
    names={entry.split(b'\t',1)[1].decode():entry.split(b'\t',1)[0].split()[-1].decode()
           for entry in tree.split(b'\0') if entry}
    suffixes={'.json','.jsonl','.npz','.pt','.zip','.gz','.py','.md','.txt'}
    def selected(name):return int.from_bytes(hashlib.sha256(name.encode()).digest()[:8],'little')%shards==shard
    for name in names:
        path=ROOT/name
        if path.suffix not in suffixes or not selected(name):continue
        if path.stat().st_size>96*1024**2:raise RuntimeError('reservation scan incomplete: file cap')
        raw=path.read_bytes()
        # Compare to the named tree so a working copy edit cannot conceal history.
        expected=names[name]
        actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        if actual!=expected:raise RuntimeError('baseline file changed before reservation: '+name)
        files.append(dict(path=name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw)))
        inspect(name,raw)
    # Available local result records are examined as well. Never read caches,
    # environments or arbitrary files outside this repository.
    for path in sorted((ROOT/'.local').rglob('*')):
        if path.is_file() and not path.is_symlink() and path.suffix in {'.json','.jsonl','.zip','.npz','.gz','.pt'} and selected(path.relative_to(ROOT).as_posix()):
            if path.stat().st_size>96*1024**2:raise RuntimeError('local evidence cap')
            raw=path.read_bytes();name=path.relative_to(ROOT).as_posix()
            files.append(dict(path=name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw)))
            inspect(name,raw)
    return dict(kind='experimental_seed_reservation_v1',baseline_commit=baseline,requested=seeds,shard=shard,shards=shards,
        reserved=[s for s in seeds if not any(h['seed']==s for h in hits)],hits=hits,
        files=files,decoded_bytes=decoded,examined_members=members,identical_content_aliases=aliases,scan_complete=True,
        scope='named tracked evidence/source tree and available repository-local result records; not external/unrecorded history',
        external_history_verified=False,world_model_inputs=False,
        scanner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),wall_s=time.monotonic()-started)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seeds',type=int,nargs='+',required=True)
    p.add_argument('--baseline',required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--shard',type=int,default=0);p.add_argument('--shards',type=int,default=1);args=p.parse_args()
    if not 1<=args.shards<=8 or not 0<=args.shard<args.shards:p.error('bounded disjoint scan shard required')
    if len(args.seeds)!=len(set(args.seeds)) or len(args.seeds)>16 or any(not 0<s<2**31 for s in args.seeds):p.error('at most sixteen unique bounded seeds')
    out=args.output.resolve()
    if not out.is_relative_to(ROOT) or out.exists():p.error('choose a fresh repository output')
    try:value=scan(args.seeds,args.baseline,args.shard,args.shards)
    except RuntimeError as error:
        out.parent.mkdir(parents=True,exist_ok=True)
        out.with_name(out.stem+'-incomplete.json').write_text(json.dumps(dict(scan_complete=False,
            requested=args.seeds,reserved=[],error=str(error)),indent=2)+'\n')
        raise
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:value[k] for k in ('requested','reserved','decoded_bytes','examined_members','wall_s')}))


if __name__=='__main__':main()
