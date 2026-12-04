"""Prepare or check static playback copies of forty already verified traces."""
import argparse
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'docs/phase-11/recorded-sensor-demo'
PROTOCOL = ROOT/'docs/adr/0107-recorded-qualified-sensor-playback.md'
SPEC = importlib.util.spec_from_file_location('recorded_sensor_review',ROOT/'scripts/review-qualified-sensor-trace.py')
reviewer = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(reviewer)


def encode(value): return json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'


def prepared():
    context = reviewer.load_context(); files = {}; entries = []
    for member in sorted(context['members']):
        raw = reviewer.saved_raw(member,context); review = reviewer.review(raw,context); value = reviewer.decode(raw)
        path = 'traces/'+member; files[path] = raw
        entries.append(dict(id=member.removesuffix('.json.gz'),pair=member.split('-')[0],file=path,bytes=len(raw),sha256=review['input_sha256'],
            frames=len(value['frames']),duration_s=value['frames'][-1]['t_s'],case=review['case'],forecasts_enabled=review['forecasts_enabled'],
            counts=review['counts'],outcome=review['outcome']))
    reviewer.require(len(entries)==40 and len({e['id'] for e in entries})==40,'forty unique recordings required')
    for pair in {e['pair'] for e in entries}:
        a,b = [e for e in entries if e['pair']==pair]
        reviewer.require(a['case']==b['case'] and a['frames']==b['frames'] and a['duration_s']==b['duration_s'] and a['outcome']==b['outcome'] and {a['forecasts_enabled'],b['forecasts_enabled']}=={False,True},'matched recording pair required')
    catalogue = dict(schema='kessel.recorded-sensor-demo-1',source_kind='recorded_synthetic',live_inference=False,field_validation=False,
        forecast_source=reviewer.SOURCE,scope=context['scope'],threshold=context['threshold'],checkpoints=context['checkpoints'],
        runtime_sha256=context['runtime_sha256'],runtime_receipt_sha256=context['runtime_receipt_sha256'],sensor_study_sha256=context['model_receipt_sha256'],
        control_qualification_sha256=context['control_qualification_sha256'],feedback_sha256=context['feedback_sha256'],entries=entries)
    files['catalogue.json'] = encode(catalogue)
    total = sum(map(len,files.values())); reviewer.require(total<=8*1024**2,'recorded data exceeds 8 MiB')
    manifest = dict(kind='recorded_sensor_demo_manifest_v1',source_archive_sha256=reviewer.sha((reviewer.D/'traces.zip').read_bytes()),
        protocol_sha256=reviewer.sha(PROTOCOL.read_bytes()),preparer_sha256=reviewer.sha(Path(__file__).read_bytes()),
        reviewer_sha256=reviewer.sha((ROOT/'scripts/review-qualified-sensor-trace.py').read_bytes()),
        runtime_receipt_sha256=context['runtime_receipt_sha256'],files={p:reviewer.sha(raw) for p,raw in files.items()},data_bytes=total,
        traces=40,new_physical_decisions=0,model_inference_calls=0,training_updates=0,browsers_started=0,sockets_bound=0)
    files['manifest.json'] = encode(manifest); return files,manifest


def run(write=False):
    files,manifest = prepared()
    reviewer.require(DEST.resolve().is_relative_to(ROOT) and (DEST/'traces').resolve().is_relative_to(ROOT),'recorded data directory escapes repository')
    if (DEST/'traces').exists():
        reviewer.require({str(p.relative_to(DEST)) for p in (DEST/'traces').iterdir()}<=set(files),'unexpected trace file')
    if write:
        (DEST/'traces').mkdir(parents=True,exist_ok=True)
        for path,raw in files.items():
            target = DEST/path; reviewer.require(not target.is_symlink(),'data file must not be a symlink'); target.write_bytes(raw)
    for path,raw in files.items():
        target = DEST/path; reviewer.require(not target.is_symlink() and target.read_bytes()==raw,'recorded playback data differs: '+path)
    print('Recorded sensor playback: 40 exact saved traces,',manifest['data_bytes'],'data bytes; no inference or physics')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__); group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--write',action='store_true'); group.add_argument('--check',action='store_true'); args = parser.parse_args(); run(args.write)


if __name__=='__main__': main()
