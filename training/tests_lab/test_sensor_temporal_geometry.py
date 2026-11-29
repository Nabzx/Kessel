import unittest

import numpy as np

from kessel_lab.sensor_temporal_geometry import window_indices, gather, sample_points, load_trend, neighbours


class TemporalGeometryTests(unittest.TestCase):
    def data(self):
        obs = np.zeros((8,65)); obs[:,3] = 1; obs[:,12] = 1; obs[:,13] = np.arange(8)*.1
        obs[:,15:40] = .4; obs[:,40:65] = 1
        previous = np.vstack((np.zeros((1,65)),obs[:-1]))
        return dict(observation=obs,previous_observation=previous,action=np.zeros((8,4)),history_present=np.arange(8) > 0,recording_id=np.zeros(8,dtype=int))

    def test_window_never_crosses_recording_gaps_or_reads_future_rows(self):
        data = self.data(); index = window_indices(data)
        np.testing.assert_array_equal(index[5],[5,4,3,2,1,0])
        data["recording_id"][4:] = 1; index = window_indices(data)
        np.testing.assert_array_equal(index[4],[4,-1,-1,-1,-1,-1])
        data["history_present"][6] = False; index = window_indices(data)
        np.testing.assert_array_equal(index[7],[7,6,-1,-1,-1,-1])
        self.assertTrue(np.all((index == -1)|(index <= np.arange(8)[:,None])))

    def test_geometry_is_translation_and_rotation_equivariant(self):
        p = np.zeros((1,15)); p[:,3] = 1; a = sample_points(p)
        p[:,:2] = [10,20]; b = sample_points(p)
        np.testing.assert_allclose(b-a,np.broadcast_to([10,20],a.shape))
        p[:,:2] = 0; p[:,2] = 1; p[:,3] = 0; c = sample_points(p)
        np.testing.assert_allclose(c[:,:,0],-a[:,:,1],atol=1e-12)
        np.testing.assert_allclose(c[:,:,1],a[:,:,0],atol=1e-12)

    def test_trend_reproduces_a_known_past_load_ramp(self):
        h = np.zeros((1,6,65)); h[0,:,8] = [500,490,480,470,460,450]
        np.testing.assert_allclose(load_trend(h,np.ones((1,6),dtype=bool)),[510])

    def test_invalid_and_absent_heights_cannot_enter_nearest_samples(self):
        data = self.data(); indices = window_indices(data)[5:6]; history,_,present = gather(data,indices)
        history[:,:,15:40] = 999; history[:,:,40:65] = 0
        history[:,0,15:40] = .3; history[:,0,40:65] = 1
        result = neighbours(history,present,history[:,0,:15])
        np.testing.assert_allclose(result["nearest"],.3)
        np.testing.assert_allclose(result["weighted"],.3)
        history[:,:,40:65] = 0; result = neighbours(history,present,history[:,0,:15])
        self.assertFalse(result["valid"].any()); self.assertTrue(np.all(result["nearest"] == 0))
