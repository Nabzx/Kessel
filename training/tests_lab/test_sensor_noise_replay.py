"""Replay the trained mixture and recorded decisions with oracle access disabled."""
import gzip
import json
import unittest
from unittest.mock import patch
import zipfile

import numpy as np
import tests_lab.test_sensor_fresh_replay as replay_assertions

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.harvest_admission import FEEDBACK
from kessel_lab.linear_feedback import load as load_feedback
from kessel_lab.start_progress import StartProgressSupervisor
from kessel_lab.sensor_temporal_study import training_data
from kessel_lab.sensor_temporal_model import history_observations
from kessel_lab.sensor_temporal_geometry import gather, window_indices
from kessel_lab.sensor_noise_model import load


class NoiseReplayTests(unittest.TestCase):
    def test_every_saved_mixture_and_training_proposal_without_physics(self):
        configure_cpu(7,threads=1); repair = ROOT/'docs/phase-11/sensor-noise-repair-evidence'; final = ROOT/'docs/phase-11/sensor-noise-evaluation-evidence'
        model,metadata = load(repair/'load.pt',ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt',ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt')
        self.assertEqual(metadata,json.loads((repair/'training.json').read_text()))
        self.assertTrue(all(k.startswith('members.') for k in model.state_dict()))
        for split in ('train','validation','evaluation'):
            if split=='train':
                data,_ = training_data(); path = repair/'train-loads.npz'
            else:
                path = repair/'validation-mixture.npz' if split=='validation' else final/'evaluation-mixture.npz'
                source = ROOT/'docs/phase-11/sensor-fresh-qualification-evidence/prospective.npz' if split=='validation' else final/'evaluation.npz'
                with np.load(source,allow_pickle=False) as a: data = {k:a[k] for k in a.files}
            with np.load(path,allow_pickle=False) as a: saved = {k:a[k] for k in a.files}
            indices = window_indices(data)
            for start in range(0,len(indices),512):
                stop = min(start+512,len(indices)); h,actions,present = gather(data,indices[start:stop])
                with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')), patch('kessel_training.wm_state.pack',side_effect=AssertionError('privileged state oracle')):
                    pred = model.predict(history_observations(h),actions,present)
                actual = dict(load=pred['observation'][:,8],reference_load=pred['load_proposals'][:,0],proposals=pred['load_proposals'],weights=pred['mixture_weights']) if split=='train' else pred
                for key in saved: np.testing.assert_allclose(actual[key],saved[key][start:stop],rtol=1e-5,atol=1e-5)

    def test_all_final_controller_decisions_without_physical_replay(self):
        configure_cpu(7,threads=1); directory = ROOT/'docs/phase-11/sensor-noise-recording-evidence'; r = json.loads((directory/'report.json').read_text())
        checker = replay_assertions.FreshReplayTests('test_replay_tolerance_keeps_discrete_and_material_changes_visible'); count = 0
        with zipfile.ZipFile(directory/'traces.zip') as z:
            for case in r['cases']:
                ep = json.loads(gzip.decompress(z.read(case['trace']))); model,_ = load_feedback(FEEDBACK); actor = StartProgressSupervisor(actuator=model.action)
                with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physical replay forbidden')), patch('kessel_training.wm_state.pack',side_effect=AssertionError('state input forbidden')):
                    for frame in ep['frames'][:-1]:
                        obs = {k:np.asarray([v]) for k,v in frame['observation'].items()}
                        np.testing.assert_allclose(actor.act(obs,frame['clearance'])[0],frame['action'],rtol=0,atol=1e-12)
                        checker.assert_supervision(actor.last,frame['supervision']); count += 1
                self.assertEqual(model.calls,case['neural_queries'])
        self.assertEqual(count,r['cost']['counts']['environment'])


if __name__=='__main__': unittest.main()
