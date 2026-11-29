import json
import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_repair_model import load as load_base
from kessel_lab.sensor_temporal_model import TemporalModel, history_observations, validate, load
from kessel_lab.sensor_temporal_geometry import gather, neighbours, window_indices
from kessel_lab.sensor_temporal_study import training_data
from kessel_lab.sensor_temporal_completion import available_frames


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


class TemporalCheckpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_cpu(7,threads=1)
        cls.directory = ROOT/"docs/phase-11/sensor-temporal-evidence"
        cls.model,cls.meta = load(cls.directory/"sensor.pt",ROOT/"docs/phase-11/sensor-repair-evidence/sensor.pt")

    def test_every_saved_holdout_prediction_replays_without_physics(self):
        self.assertEqual(self.meta,json.loads((self.directory/"training.json").read_text()))
        for split,directory in (("validation",self.directory),("evaluation",ROOT/"docs/phase-11/sensor-temporal-completion-evidence")):
            with np.load(directory/f"{split}.npz",allow_pickle=False) as a: data = {k:a[k] for k in a.files}
            with np.load(directory/f"{split}-windows.npz",allow_pickle=False) as a: indices = a["indices"]
            with np.load(directory/f"{split}-temporal.npz",allow_pickle=False) as a: saved = {k:a[k] for k in a.files}
            for start in range(0,len(indices),512):
                stop = min(start+512,len(indices)); h,actions,present = gather(data,indices[start:stop])
                with patch("kessel_training.environment.LoaderEnv.step",side_effect=AssertionError("physics oracle")), patch("kessel_training.wm_state.pack",side_effect=AssertionError("state oracle")):
                    result = self.model.predict(history_observations(h),actions,present)
                for key in saved: np.testing.assert_allclose(result[key],saved[key][start:stop],rtol=1e-5,atol=1e-5)
        base,_ = load_base(ROOT/"docs/phase-11/sensor-repair-evidence/sensor.pt")
        for key,value in base.state_dict().items(): np.testing.assert_array_equal(self.model.base.state_dict()[key],value)

    def test_residual_normalisation_excludes_confidence_episodes(self):
        data,meta = training_data()
        with np.load(self.directory/"train-base.npz",allow_pickle=False) as a: base = a["observation"]
        indices = window_indices(data); main = data["recording_id"]%5 != 0; residuals = []
        for start in range(0,len(indices),512):
            stop = min(start+512,len(indices)); h,_,present = gather(data,indices[start:stop])
            local = neighbours(h,present,base[start:stop,:15]); target = data["next_observation"][start:stop]
            valid = (target[:,40:65] == 1)&main[start:stop,None]
            residuals.append((target[:,15:40]-local["nearest"])[valid])
        self.assertAlmostEqual(max(float(np.concatenate(residuals).std()),.01),self.meta["height_scale"],places=10)
        self.assertEqual(set(self.meta["confidence_episode_ids"]),{e["id"] for e in meta if e["id"]%5 == 0})

    def test_missing_terminal_packet_is_omitted_and_interior_missing_data_rejected(self):
        sensor = {"observation":{"proprio":[0]*15}}
        episode = {"frames":[sensor,sensor,{"state":[999]*102}]}
        converted,count = available_frames(episode)
        self.assertEqual(count,1); self.assertEqual(converted["frames"],[sensor,sensor])
        self.assertEqual(len(episode["frames"]),3)
        for frames in ([{},sensor], [sensor,{"action":[0,0,0,0]}]):
            with self.assertRaises(ValueError): available_frames({"frames":frames})
