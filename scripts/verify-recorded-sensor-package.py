"""Independently check local recorded-preview ZIP boundaries and dependencies."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path,PurePosixPath
import posixpath
import re
import stat
import struct
import zipfile

ROOT=Path(__file__).resolve().parents[1]
VIEW='docs/phase-11/recorded-sensor-demo'
CAP=32*1024**2
GENERATED={'index.html','README.txt','data/experience.json','docs/phase-11/recorded-sensor-playback.md',VIEW+'/index.html'}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(value,message):
    if not value:raise ValueError(message)
def safe(name):
    p=PurePosixPath(name);need(not p.is_absolute() and p.as_posix()==name and not any(x.startswith('.') or x in ('..','.') for x in p.parts) and '\\' not in name and ':' not in name,'unsafe package path')
    need(p.parts[0] in ('assets','js','css','docs','data') or name in ('index.html','README.txt','LICENSE','package-manifest.json'),'private package path')
    need(name=='LICENSE' or p.suffix in ('.html','.js','.mjs','.css','.json','.gz','.jpg','.jpeg','.png','.webp','.glb','.woff2','.md','.txt'),'private or executable package file');return name
class Links(HTMLParser):
    def __init__(self):super().__init__();self.paths=[]
    def handle_starttag(self,tag,attrs):
        if tag=='base':return
        for key,value in attrs:
            if key in ('href','src') and value:self.paths.append(value)
def source_bytes(name):
    safe(name);path=ROOT/name
    need(path.resolve().is_relative_to(ROOT) and not any(p.is_symlink() for p in (path,*path.parents) if p.is_relative_to(ROOT)),'symlink or escaped source copy')
    need(path.is_file(),'source copy missing');return path.read_bytes()
def verify(path):
    path=Path(path).resolve();need(path.is_relative_to(ROOT) and path.is_file() and path.stat().st_size<=CAP,'bounded repository-local archive required')
    with zipfile.ZipFile(path) as z:
        rows=z.infolist();need(len(rows)<=256 and len({r.filename for r in rows})==len(rows) and sum(r.file_size for r in rows)<=CAP,'archive duplicate/file/byte cap differs')
        for row in rows:safe(row.filename);need(not stat.S_ISLNK(row.external_attr>>16) and row.file_size<=16*1024**2,'archive symlink or oversized member')
        files={r.filename:z.read(r) for r in rows}
    need('package-manifest.json' in files,'package manifest missing');m=json.loads(files['package-manifest.json'])
    need(m['kind']=='kessel-recorded-sensor-preview-1' and m['source_kind']=='recorded_synthetic' and m['live_inference'] is False and m['recordings']==40,'package source differs')
    need(all(m[k]==0 for k in ('new_physical_decisions','model_inference_calls','training_updates','browsers_started','sockets_bound')),'package cost/source claim differs')
    payload=set(files)-{'package-manifest.json'};need(set(m['files'])==payload and m['file_count']==len(payload) and m['bytes']==sum(len(files[p]) for p in payload),'package manifest boundaries differ')
    for name in payload:need(sha(files[name])==m['files'][name],'package checksum differs: '+name)
    need(m['source_manifest_sha256']==sha((ROOT/VIEW/'manifest.json').read_bytes()) and m['source_catalogue_sha256']==sha((ROOT/VIEW/'catalogue.json').read_bytes()),'recorded source references differ')
    need(m['packer_sha256']==sha((ROOT/'scripts/package-recorded-sensor-demo.py').read_bytes()),'package producer reference differs')
    for name in payload-GENERATED:need(files[name]==source_bytes(name),'source copy differs: '+name)
    html=files[VIEW+'/index.html'].decode();expected=(ROOT/VIEW/'index.html').read_text().replace('href="docs/phase-11/phase-memory-demo/">Recorded evaluation','href="docs/phase-11/recorded-sensor-playback.md">Recorded scope');need(html==expected,'preview HTML source differs')
    need('Recorded synthetic playback' in html and 'No live inference' in html and '<meta http-equiv' not in files['index.html'].decode().lower(),'recorded labels or explicit landing navigation differ')
    imports=json.loads(re.search(r'<script type="importmap">(.*?)</script>',html,re.S)[1])['imports'];required={'package-manifest.json','index.html','README.txt','data/experience.json','docs/phase-11/recorded-sensor-playback.md','LICENSE','assets/README.md','assets/authored/README.md','assets/textures/README.md','assets/vendor/THREE-LICENSE.txt'};visited=set()
    def resolve(parent,name):
        need(not re.match(r'^[A-Za-z]+:',name) and not name.startswith('/'),'external runtime dependency');return safe(posixpath.normpath(posixpath.join(posixpath.dirname(parent),name)))
    def visit(name):
        name=safe(name);need(name in files,'missing dependency: '+name);required.add(name)
        if name in visited:return
        visited.add(name)
        if name.endswith(('.js','.mjs')):
            text=re.sub(r'/\*.*?\*/','',files[name].decode(),flags=re.S)
            for item in re.findall(r'^\s*(?:import|export)\s+[^;]*?\bfrom\s*[\'"]([^\'"]+)[\'"]',text,re.M):visit(resolve(name,item) if item.startswith('.') else safe(imports[item].removeprefix('./')))
        elif name.endswith('.css'):
            for item in re.findall(r'url\([\'"]?([^\)\'"\s]+)',files[name].decode()):visit(resolve(name,item))
    parser=Links();parser.feed(html)
    for name in parser.paths:visit(name+'index.html' if name.endswith('/') else name)
    visit(VIEW+'/index.html')
    config=json.loads(files['data/experience.json']);need(set(config['assets'])=={'ore','floor','loader'},'broad scene/private data in preview')
    for name in (*config['assets'].values(),config['visuals']['authored']['reference_loader']['path']):visit(name)
    rig=files[config['visuals']['authored']['reference_loader']['path']];need(rig[:4]==b'glTF','packaged rig differs');length,kind=struct.unpack_from('<II',rig,12);need(kind==0x4e4f534a,'rig JSON chunk missing');gltf=json.loads(rig[20:20+length]);need(all('uri' not in x or x['uri'].startswith('data:') for key in ('buffers','images') for x in gltf.get(key,[])),'external rig dependency')
    visit(VIEW+'/catalogue.json');visit(VIEW+'/manifest.json');catalogue=json.loads(files[VIEW+'/catalogue.json']);need(len(catalogue['entries'])==40,'forty preview recordings required')
    for entry in catalogue['entries']:visit(VIEW+'/'+entry['file']);need(sha(files[VIEW+'/'+entry['file']])==entry['sha256'],'original recording bytes differ')
    need(required==set(files),'unnecessary, missing or private preview files')
    return dict(kind='verified_recorded_preview_v1',files=len(files),payload_bytes=m['bytes'],archive_bytes=path.stat().st_size,archive_sha256=sha(path.read_bytes()),recordings=40,model_inference_calls=0,new_physical_decisions=0,browsers_started=0,sockets_bound=0)
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('path',type=Path);args=parser.parse_args();print(json.dumps(verify(args.path),indent=2))
if __name__=='__main__':main()
