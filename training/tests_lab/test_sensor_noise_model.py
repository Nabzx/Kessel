import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_noise_model import stability, NoiseMixture, prepare_noise
from kessel_lab.sensor_temporal_model import load, history_observations
from kessel_lab.sensor_temporal_geometry import gather, window_indices
from kessel_lab.sensor_speed_variant import SpeedVariant
from kessel_lab.sensor_noise_study import sampling


class NoiseModelTests(unittest.TestCase):
    def test_sampler_reads_only_declared_metadata(self):
        allowed = dict(noise_scale=np.array([0.,1.,1.]),recording_id=np.array([0,1,1]))
        class MetadataOnly:
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def __getitem__(self,key): return allowed[key]
        with patch('kessel_lab.sensor_noise_study.np.load',return_value=MetadataOnly()):
            scales,noisy = sampling(dict(recording_id=allowed['recording_id']))
        np.testing.assert_array_equal(scales,allowed['noise_scale']); np.testing.assert_array_equal(noisy,[False,True,True])

    def test_stability_is_causal_and_handles_one_sample(self):
        h = np.zeros((2,6,65)); h[0,:,8] = [50,40,30,20,10,0]; h[1,:,8] = [25,999,999,999,999,999]
        present = np.array([[1]*6,[1,0,0,0,0,0]],dtype=bool); s = stability(h,present)
        np.testing.assert_allclose(s[0,1:], [0,.2,.2,1,0,1,.5],atol=1e-7)
        np.testing.assert_allclose(s[1],[0,0,0,0,0,0,1/6,0],atol=1e-7)

    def test_gate_keeps_frozen_outputs_and_rejects_noise_metadata_at_inference(self):
        configure_cpu(7,threads=1); temporal,_ = load(ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt',ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt')
        frozen = SpeedVariant(temporal,'blend50'); model = NoiseMixture(frozen)
        with np.load(ROOT/'docs/phase-11/sensor-fresh-qualification-evidence/prospective.npz',allow_pickle=False) as a: data = {k:a[k] for k in a.files}
        h,actions,present = gather(data,window_indices(data)[[0,91,1200]])
        with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')),patch('kessel_training.wm_state.pack',side_effect=AssertionError('physical labels')):
            prepared = prepare_noise(h,actions,present,frozen); pred = model.predict(history_observations(h),actions,present)
        self.assertEqual(prepared['features'].shape,(3,179))
        np.testing.assert_array_equal(pred['observation'][:,:8],prepared['reference'][:,:8]); np.testing.assert_array_equal(pred['observation'][:,9:],prepared['reference'][:,9:])
        np.testing.assert_allclose(pred['observation'][:,8],prepared['proposals'].mean(axis=1),atol=1e-12)
        for k in ('disagreement','input_usable','expected_errors'): np.testing.assert_array_equal(pred[k],prepared[k])
        for extra in ('noise_scale','phase','physical_load','seed'):
            with self.assertRaises(ValueError): model.predict({**history_observations(h),extra:np.zeros(3)},actions,present)
        self.assertTrue(all(k.startswith('members.') for k in model.state_dict()))


if __name__=='__main__': unittest.main()
