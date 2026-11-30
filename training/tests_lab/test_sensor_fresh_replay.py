"""Replay saved sensor predictions and commands without another physical step."""
import gzip
import json
import unittest
from unittest.mock import patch
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.harvest_admission import FEEDBACK
from kessel_lab.linear_feedback import load as load_feedback
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_temporal_model import load, history_observations
from kessel_lab.sensor_temporal_geometry import gather, window_indices
from kessel_lab.sensor_speed_variant import SpeedVariant
from kessel_lab.start_progress import StartProgressSupervisor
from kessel_lab.study_tools import encode


class FreshReplayTests(unittest.TestCase):
    def test_all_saved_predictions_without_state_or_physics(self):
        configure_cpu(7,threads=1); directory = ROOT/'docs/phase-11/sensor-fresh-qualification-evidence'
        model,_ = load(ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt',ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt')
        variant = SpeedVariant(model,'blend50')
        for split in ('prospective','evaluation'):
            with np.load(directory/f'{split}.npz',allow_pickle=False) as a: data = {k:a[k] for k in a.files}
            with np.load(directory/f'{split}-blend50.npz',allow_pickle=False) as a: saved = {k:a[k] for k in a.files}
            indices = window_indices(data)
            for start in range(0,len(indices),512):
                stop = min(start+512,len(indices)); h,actions,present = gather(data,indices[start:stop])
                with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')), patch('kessel_training.wm_state.pack',side_effect=AssertionError('state oracle')):
                    pred = variant.predict(history_observations(h),actions,present)
                for key in saved: np.testing.assert_allclose(pred[key],saved[key][start:stop],rtol=1e-5,atol=1e-5)

    def test_every_recorded_command_and_supervisor_decision_without_physics(self):
        configure_cpu(7,threads=1); directory = ROOT/'docs/phase-11/sensor-fresh-recording-evidence'
        report = json.loads((directory/'report.json').read_text()); decisions = 0
        with zipfile.ZipFile(directory/'traces.zip') as z:
            for case in report['cases']:
                ep = json.loads(gzip.decompress(z.read(case['trace']))); model,_ = load_feedback(FEEDBACK); actor = StartProgressSupervisor(actuator=model.action)
                with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physical replay forbidden')), patch('kessel_training.wm_state.pack',side_effect=AssertionError('state input forbidden')):
                    for frame in ep['frames'][:-1]:
                        observation = {k:np.asarray([v]) for k,v in frame['observation'].items()}
                        action = actor.act(observation,frame['clearance'])
                        self.assertEqual(action[0].tolist(),frame['action'])
                        self.assertEqual(encode(actor.last),encode(frame['supervision'])); decisions += 1
                self.assertEqual(model.calls,case['neural_queries'])
        self.assertEqual(decisions,report['cost']['counts']['environment'])


if __name__ == '__main__': unittest.main()
