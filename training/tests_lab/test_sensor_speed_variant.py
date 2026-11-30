import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_temporal_model import load,history_observations
from kessel_lab.sensor_temporal_geometry import gather,window_indices
from kessel_lab.sensor_speed_variant import SpeedVariant,prepare_speed


class SpeedVariantTests(unittest.TestCase):
    def test_saved_speed_candidates_replay_and_only_speed_changes(self):
        configure_cpu(7,threads=1);model,_=load(ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt',ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt');directory=ROOT/'docs/phase-11/sensor-speed-qualification-evidence'
        for split,source in (('validation',ROOT/'docs/phase-11/sensor-recording-cohort-evidence'),('evaluation',directory)):
            with np.load(source/f'{split}.npz',allow_pickle=False) as a:data={k:a[k] for k in a.files}
            indices=window_indices(data);outputs={}
            for mode in ('blend50','causal'):
                variant=SpeedVariant(model,mode)
                with np.load(directory/f'{split}-{mode}.npz',allow_pickle=False) as a:saved={k:a[k] for k in a.files}
                result=[]
                for start in range(0,len(indices),512):
                    stop=min(start+512,len(indices));h,actions,present=gather(data,indices[start:stop])
                    with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')),patch('kessel_training.wm_state.pack',side_effect=AssertionError('state oracle')):
                        p=variant.predict(history_observations(h),actions,present)
                    for key in saved:np.testing.assert_allclose(p[key],saved[key][start:stop],rtol=1e-5,atol=1e-5)
                    result.append(p['observation'])
                outputs[mode]=np.concatenate(result)
            np.testing.assert_array_equal(outputs['blend50'][:,:4],outputs['causal'][:,:4]);np.testing.assert_array_equal(outputs['blend50'][:,5:],outputs['causal'][:,5:])
