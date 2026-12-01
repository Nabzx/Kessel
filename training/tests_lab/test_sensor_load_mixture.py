"""Check load-only changes and causal bounded proposals without simulation."""
import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_temporal_model import load, history_observations
from kessel_lab.sensor_temporal_geometry import gather, window_indices
from kessel_lab.sensor_speed_variant import SpeedVariant
from kessel_lab.sensor_load_mixture import LoadMixture, prepare_load


class LoadMixtureTests(unittest.TestCase):
    def test_uniform_gate_changes_only_load_and_keeps_the_score(self):
        configure_cpu(7,threads=1); temporal,_ = load(ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt',ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt')
        frozen = SpeedVariant(temporal,'blend50'); model = LoadMixture(frozen)
        with np.load(ROOT/'docs/phase-11/sensor-fresh-qualification-evidence/prospective.npz',allow_pickle=False) as a: data = {k:a[k] for k in a.files}
        indices = window_indices(data)[[0,91,1200,2000]]; h,actions,present = gather(data,indices)
        with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')), patch('kessel_training.wm_state.pack',side_effect=AssertionError('privileged state')):
            prepared = prepare_load(h,actions,present,frozen); pred = model.predict(history_observations(h),actions,present)
        np.testing.assert_array_equal(pred['observation'][:,:8],prepared['reference'][:,:8]); np.testing.assert_array_equal(pred['observation'][:,9:],prepared['reference'][:,9:])
        np.testing.assert_allclose(pred['observation'][:,8],prepared['proposals'].mean(axis=1),rtol=0,atol=1e-12)
        np.testing.assert_array_equal(pred['mixture_weights'],np.full((len(h),4),.25))
        for key in ('disagreement','expected_errors','input_usable'): np.testing.assert_array_equal(pred[key],prepared[key])
        self.assertTrue((pred['load_proposals']>=0).all() and (pred['load_proposals']<=3500).all())
        self.assertTrue(all(k.startswith('members.') for k in model.state_dict()))
        self.assertTrue(all(not p.requires_grad for p in temporal.parameters()))
        with self.assertRaises(ValueError): model.predict({**history_observations(h),'state':np.zeros((len(h),102))},actions,present)


if __name__ == '__main__': unittest.main()
