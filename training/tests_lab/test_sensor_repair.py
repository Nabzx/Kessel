import unittest
from unittest.mock import patch

import numpy as np

from kessel_lab.sensor_model import observations
from kessel_lab.sensor_repair_model import SensorRepair, causal_prior, prior_predict


def samples():
    current = np.zeros((2,65)); current[:,3] = 1; current[:,4] = .3; current[:,8] = 500
    current[:,12] = 1; current[:,13] = .1; current[:,15:40] = .2; current[:,40:65] = 1
    previous = current.copy(); previous[:,13] = 0; previous[:,4] = .25; previous[:,8] = 490
    return current,previous


class SensorRepairTests(unittest.TestCase):
    def test_conventional_prior_uses_only_available_past_motion_and_load(self):
        current,previous = samples(); predicted = causal_prior(current,previous,[True,False])
        np.testing.assert_allclose(predicted[:,0],[.03,.03])
        np.testing.assert_allclose(predicted[:,4],[.35,.3])
        np.testing.assert_allclose(predicted[:,8],[510,500])
        np.testing.assert_array_equal(predicted[:,15:40],current[:,15:40])
        self.assertTrue(np.all(predicted[:,13] == .2))

    def test_future_gapped_or_missing_history_and_privileged_inputs_are_rejected(self):
        current,previous = samples(); action = np.zeros((2,4)); model = SensorRepair(np.ones(15),np.ones(25))
        for time in (.2,-.3):
            previous[:,13] = time
            with self.assertRaises(ValueError): model.predict(observations(current),action,observations(previous),action)
        with self.assertRaises(ValueError): model.predict(observations(current),action,history_present=[True,True])
        with self.assertRaises(ValueError): model.predict({**observations(current),"state":np.zeros((2,102))},action)

    def test_sensor_prediction_has_no_simulator_oracle_and_preserves_translation(self):
        current,previous = samples(); action = np.zeros((2,4)); model = SensorRepair(np.ones(15),np.ones(25))
        with patch("kessel_training.environment.LoaderEnv.step",side_effect=AssertionError("physics oracle")), patch("kessel_training.wm_state.pack",side_effect=AssertionError("state oracle")):
            first = model.predict(observations(current),action,observations(previous),action)
            current[:,:2] += 100; previous[:,:2] += 100
            second = model.predict(observations(current),action,observations(previous),action)
            prior = prior_predict(observations(current),action)
        np.testing.assert_allclose(second["observation"][:,:2]-first["observation"][:,:2],100)
        np.testing.assert_allclose(second["observation"][:,2:],first["observation"][:,2:])
        self.assertFalse(first["privileged_inputs"]); self.assertEqual(prior["source"],"conventional_causal_sensor_prior")
