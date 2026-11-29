import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_repair_model import load as load_base
from kessel_lab.sensor_temporal_model import TemporalModel, history_observations, validate


def history():
    values = np.zeros((2,6,65)); values[:,:,3] = 1; values[:,:,12] = 1
    values[:,:,13] = .5-.1*np.arange(6); values[:,:,8] = 500
    values[:,:,15:40] = .2; values[:,:,40:65] = 1
    return values,np.zeros((2,6,4)),np.ones((2,6),dtype=bool)


class TemporalModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_cpu(7,threads=1); base,_ = load_base(ROOT/"docs/phase-11/sensor-repair-evidence/sensor.pt")
        cls.model = TemporalModel(1,.01,base)

    def test_future_gaps_unknown_fields_and_history_after_missing_slots_are_rejected(self):
        values,actions,present = history(); obs = history_observations(values)
        for stamp in (.6,.1):
            obs["proprio"][0,1,13] = stamp
            with self.assertRaises(ValueError): validate(obs,actions,present)
        values,actions,present = history(); obs = history_observations(values); present[0,1] = False
        with self.assertRaises(ValueError): validate(obs,actions,present)
        with self.assertRaises(ValueError): validate({**obs,"state":np.zeros((2,102))},actions,present)

    def test_prediction_is_sensor_only_and_initial_heads_preserve_base_load(self):
        values,actions,present = history()
        with patch("kessel_training.environment.LoaderEnv.step",side_effect=AssertionError("physics oracle")), patch("kessel_training.wm_state.pack",side_effect=AssertionError("state oracle")):
            result = self.model.predict(history_observations(values),actions,present)
        self.assertFalse(result["privileged_inputs"])
        self.assertEqual(result["observation"].shape,(2,65)); self.assertTrue(np.isfinite(result["observation"]).all())
        self.assertTrue(np.all(result["observation"][:,15:40] >= 0))
        self.assertTrue(all(not p.requires_grad for p in self.model.base.parameters()))

    def test_absent_past_is_masked_and_missing_range_cannot_be_usable(self):
        values,actions,present = history(); present[:,1:] = False
        values[:,1:] = 0; values[:,:,40:65] = 0; values[:,:,12] = 0
        result = self.model.predict(history_observations(values),actions,present)
        self.assertFalse(result["input_usable"].any())
