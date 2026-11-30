import unittest

import numpy as np

from kessel_lab.sensor_recording_cohorts import coverage, metadata_jobs


class RecordingCohortTests(unittest.TestCase):
    def test_fixed_metadata_uses_disjoint_bases_and_one_controller_per_source(self):
        jobs = metadata_jobs()
        self.assertEqual(len(jobs['validation']),17); self.assertEqual(len(jobs['evaluation']),30)
        self.assertFalse({j['seed'] for j in jobs['validation']}&{j['seed'] for j in jobs['evaluation']})
        self.assertEqual(len({j['sha256'] for v in jobs.values() for j in v}),47)

    def test_duplicate_blocked_rows_cannot_inflate_coverage(self):
        x = np.zeros((80,65)); x[:,3]=1; x[:,12]=1; x[:,40:65]=1
        data = dict(observation=x,action=np.zeros((80,4)),next_observation=x.copy(),recording_id=np.repeat(np.arange(4),20))
        meta = [dict(id=i,family='blocked',seed=200+i,start=20*i,stop=20*(i+1)) for i in range(4)]
        result = coverage(data,meta)
        self.assertFalse(result['passed']); self.assertEqual(len(result['duplicates']),79)
        blocked = next(f for f in result['families'] if f['family']=='blocked')
        self.assertEqual(blocked['unique_usable_rows'],1)
