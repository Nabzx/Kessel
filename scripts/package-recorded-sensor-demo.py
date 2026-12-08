"""Create a bounded, deterministic repository-local recorded sensor preview."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path,PurePosixPath
import posixpath
import re
import zipfile

ROOT=Path(__file__).resolve().parents[1]
VIEW='docs/phase-11/recorded-sensor-demo'
CAP=32*1024**2
MAX_FILES=256

def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
def need(ok,message):
    if not ok:raise ValueError(message)
def safe(name):
    p=PurePosixPath(name);need(not p.is_absolute() and name==p.as_posix() and not any(x in ('','..','.') or x.startswith('.') for x in p.parts) and '\\' not in name and ':' not in name,'unsafe preview path')
    need(p.parts[0] in ('assets','js','css','docs','data') or name in ('index.html','README.txt','LICENSE','package-manifest.json'),'private preview path')
    need(name=='LICENSE' or p.suffix in ('.html','.js','.mjs','.css','.json','.gz','.jpg','.jpeg','.png','.webp','.glb','.woff2','.md','.txt'),'unsupported preview file');return name

def files_for_preview():
    spec=importlib.util.spec_from_file_location('portable_recorded_inputs',ROOT/'scripts/prepare-recorded-sensor-demo.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.run(False)
    files={};html=(ROOT/VIEW/'index.html').read_text();imports=json.loads(re.search(r'<script type="importmap">(.*?)</script>',html,re.S)[1])['imports'];visited=set()
    def add(name,raw=None):
        name=safe(name);path=ROOT/name
        if raw is None:
            need(path.resolve().is_relative_to(ROOT) and not any(p.is_symlink() for p in (path,*path.parents) if p.is_relative_to(ROOT)),'symlink in preview source');raw=path.read_bytes()
        files[name]=raw;need(len(files)<=MAX_FILES and sum(map(len,files.values()))<=CAP,'preview exceeds file/byte cap')
    def resolve(parent,path):
        need(not re.match(r'^[a-zA-Z]+:',path) and not path.startswith('/'),'external preview dependency');return safe(posixpath.normpath(posixpath.join(posixpath.dirname(parent),path)))
    def visit(name):
        if name in visited:return
        visited.add(name);add(name)
        if name.endswith(('.js','.mjs')):
            code=re.sub(r'/\*.*?\*/','',files[name].decode(),flags=re.S)
            for path in re.findall(r'^\s*(?:import|export)\s+[^;]*?\bfrom\s*[\'"]([^\'"]+)[\'"]',code,re.M):
                visit(resolve(name,path) if path.startswith('.') else safe(imports[path].removeprefix('./')))
        elif name.endswith('.css'):
            for path in re.findall(r'url\([\'"]?([^\)\'"\s]+)',files[name].decode()):visit(resolve(name,path))
    for name in ('viewer.js','viewer.css'):visit(VIEW+'/'+name)
    for path in sorted((ROOT/VIEW/'traces').iterdir()):add(VIEW+'/traces/'+path.name)
    for name in ('catalogue.json','manifest.json'):add(VIEW+'/'+name)
    config=json.loads((ROOT/'data/experience.json').read_text());assets={k:config['assets'][k] for k in ('ore','floor','loader')};rig=config['visuals']['authored']['reference_loader']
    for path in (*assets.values(),rig['path'],'assets/fonts/space-grotesk-latin.woff2','assets/README.md','assets/authored/README.md','assets/textures/README.md','assets/vendor/THREE-LICENSE.txt','LICENSE'):add(path)
    add('data/experience.json',encoded(dict(source='Recorded preview asset selection; no operating figures',assets=assets,visuals={'authored':{'reference_loader':rig}})))
    html=html.replace('href="docs/phase-11/phase-memory-demo/">Recorded evaluation','href="docs/phase-11/recorded-sensor-playback.md">Recorded scope')
    add(VIEW+'/index.html',html.encode())
    add('index.html',b'<!doctype html><html lang="en"><meta charset="utf-8"><title>Kessel recorded preview</title><p>Recorded synthetic playback. No live inference.</p><a href="docs/phase-11/recorded-sensor-demo/">Open recorded sensor playback</a></html>\n')
    add('README.txt',b'Serve this folder with python3 -m http.server 8080 --bind 127.0.0.1, then open http://127.0.0.1:8080/docs/phase-11/recorded-sensor-demo/.\nNo server was started to create this package. HTTPS or localhost is required for Web Crypto. Forty existing recorded synthetic traces; no live model, physics or machine connection. Browser/GPU/human visual and field acceptance remain separate.\n')
    add('docs/phase-11/recorded-sensor-playback.md',b'# Recorded preview scope\n\nForty verified recorded synthetic traces, with both forecast arms for twenty cases. Playback starts paused and uses exact saved frames. Accepted forecasts can miss, shortened comparisons stay withheld and controlled holds are not deliveries. Source labels, received errors, causal input history and local masked-cell comparisons remain inspectable. No model, physics, machine interface or publication is included.\n\nFull evidence and limitations remain in the source repository: https://github.com/Nabzx/Kessel/blob/main/docs/phase-11/recorded-sensor-playback.md\n\nOriginal asset notices and licences are included under assets/ and LICENSE. Source metadata/hashes identify recorded synthetic evidence, not hardware authenticity or field safety.\n')
    manifest=dict(kind='kessel-recorded-sensor-preview-1',source_kind='recorded_synthetic',live_inference=False,recordings=40,entry_path=VIEW+'/index.html',
        source_manifest_sha256=sha((ROOT/VIEW/'manifest.json').read_bytes()),source_catalogue_sha256=sha((ROOT/VIEW/'catalogue.json').read_bytes()),packer_sha256=sha(Path(__file__).read_bytes()),
        files={p:sha(raw) for p,raw in sorted(files.items())},bytes=sum(map(len,files.values())),file_count=len(files),new_physical_decisions=0,model_inference_calls=0,training_updates=0,browsers_started=0,sockets_bound=0)
    files['package-manifest.json']=encoded(manifest);need(len(files)<=MAX_FILES and sum(map(len,files.values()))<=CAP,'preview exceeds cap');return files,manifest

def write(files,output):
    need(len(files)<=MAX_FILES and sum(map(len,files.values()))<=CAP,'preview exceeds cap')
    for name,raw in files.items():safe(name);need(isinstance(raw,bytes),'preview bytes required')
    output=Path(output).resolve();need(output.is_relative_to(ROOT/'.local') and output!=ROOT/'.local','preview output must stay under repo .local')
    archive=Path(str(output)+'.zip');need(not output.exists() and not archive.exists(),'choose an unused preview output')
    output.mkdir(parents=True)
    for name,raw in sorted(files.items()):path=output/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(files.items()):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16;info.compress_type=zipfile.ZIP_STORED if name.endswith('.gz') else zipfile.ZIP_DEFLATED;z.writestr(info,raw,compresslevel=9)
    need(archive.stat().st_size<=CAP,'preview archive exceeds cap');return archive

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();files,manifest=files_for_preview();archive=write(files,args.output)
    print('Portable recorded preview:',archive.relative_to(ROOT),';',manifest['file_count'],'payload files;',manifest['bytes'],'bytes; no browser or service')
if __name__=='__main__':main()
