import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('experimental_realism_audit',ROOT/'scripts/audit-experimental-realism.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class DiagnosticComparison(unittest.TestCase):
    def test_only_tiny_float_roundoff_is_accepted(self):
        self.assertIsNone(audit.mismatch({'error':0.01},{'error':0.01+1e-15}))
        self.assertIsNotNone(audit.mismatch({'error':0.01},{'error':0.01001}))

    def test_counts_flags_hashes_types_and_shapes_remain_exact(self):
        for a,b in [(1,2),(1,True),(True,False),('abc','abd'),([1],[1,2]),({'a':1},{'b':1}),
                    (0,0.0),(None,0),(float('nan'),float('nan'))]:
            self.assertIsNotNone(audit.mismatch(a,b))
        self.assertIn('$.a[0]',audit.mismatch({'a':[1]},{'a':[2]}))


if __name__ == '__main__': unittest.main()
