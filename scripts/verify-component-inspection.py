"""Independently check the headless component inspection against saved evidence."""

import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/phase-11/experimental-realism/components'


def verify():
    with zipfile.ZipFile(OUT/'inspection.zip') as z:
        if len(z.infolist())!=2 or set(z.namelist())!={'manifest.json','report.json'}:
            raise ValueError('unexpected inspection archive members')
        if any(v.file_size>4*1024**2 or v.compress_size>4*1024**2 for v in z.infolist()):
            raise ValueError('inspection member byte cap exceeded')
        manifest=json.loads(z.read('manifest.json'));raw=z.read('report.json')
        if manifest['files']!={'report.json':hashlib.sha256(raw).hexdigest()}:
            raise ValueError('inspection digest differs')
        if raw!=json.dumps(json.loads((OUT/'report.json').read_bytes()),sort_keys=True,indent=2,allow_nan=False).encode():
            raise ValueError('inspection does not retain the saved evidence')
        report=json.loads(raw)
        if manifest['field_validation'] is not False or report['field_validation'] is not False:
            raise ValueError('unsupported field claim')
        catalogue=json.loads((ROOT/'docs/phase-11/recorded-sensor-demo/catalogue.json').read_bytes())
        cases={r['id']:r for r in report['cases']}
        if set(cases)!={r['id'] for r in catalogue['entries']} or len(report['cases'])!=40:
            raise ValueError('inspection omitted a recording')
        for entry in catalogue['entries']:
            row=cases[entry['id']]
            if row['source_sha256']!=entry['sha256'] or row['high_errors']!=entry['counts']['accepted_measured_high_error']:
                raise ValueError('inspection altered a source or measured miss')
        if sum(r['high_errors'] for r in cases.values())!=118:raise ValueError('accepted misses differ')
        if report['snapshot_replay']['accuracy_against_machine'] is not False:raise ValueError('replay became a machine claim')
    print('Headless component inspection: all forty recordings, 118 accepted misses and explicit model/control identities retained')


if __name__=='__main__':verify()
