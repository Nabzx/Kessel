"""Exercise nested lineage checks without policy or environment execution."""
import gzip
import io
import json
import unittest
import zipfile

import numpy as np

from kessel_lab.sensor_fresh_audit import Audit
from kessel_lab.study_tools import Budget, sha
from kessel_lab.sensor_fresh_recordings import same_metadata


class FreshAuditTests(unittest.TestCase):
    def test_json_metadata_preserves_values_and_normalises_tuples(self):
        self.assertTrue(same_metadata(dict(obstacles=()),dict(obstacles=[])))
        self.assertFalse(same_metadata(dict(obstacles=((1,2),)),dict(obstacles=[[1,3]])))

    def scanner(self, baseline=None):
        state = np.arange(102,dtype=float)/113
        fingerprints = {kind+dt:sha(a.astype(dt).tobytes()) for dt in ('<f8','<f4') for kind,a in (('state',state),('pile',state[15:79]))}
        row = dict(seed=207431, fingerprints=fingerprints, first_pile_cell=float(state[15]))
        return Audit(dict(inventory=baseline or {}),[row],Budget(10)),state

    def test_nested_gzip_jsonl_and_numeric_fingerprints(self):
        scanner,state = self.scanner(); buf = io.BytesIO(); numeric = io.BytesIO()
        np.savez(numeric,states=state.astype('<f4')[None,:])
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('record.jsonl.gz',gzip.compress(b'{"source_case":{"seed":207431}}\n{"sample":1}\n'))
            z.writestr('states.npz',numeric.getvalue())
        scanner.scan(buf.getvalue(),'bundle.zip','fixture')
        hits = [h for r in scanner.hits for h in r['hits']]
        self.assertTrue(any(h['kind']=='seed' for h in hits))
        self.assertTrue(any(h['kind']=='state' for h in hits))
        self.assertTrue(any(h['kind']=='pile' for h in hits))

    def test_immutable_reuse_and_unreadable_input(self):
        raw = json.dumps(dict(unrelated=1)).encode()
        scanner,_ = self.scanner({sha(raw):dict(format='.json')})
        scanner.scan(raw,'known.json','first'); scanner.scan(raw,'known.json','second')
        self.assertEqual(scanner.reused,1)
        self.assertEqual(scanner.inventory[sha(raw)]['locations'],['first','second'])
        scanner.attempt(b'{broken','new.json','malformed')
        self.assertEqual(len(scanner.errors),1)


if __name__ == '__main__': unittest.main()
