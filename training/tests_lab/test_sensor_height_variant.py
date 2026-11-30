import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.sensor_temporal_model import load,history_observations
from kessel_lab.sensor_temporal_geometry import gather,window_indices
from kessel_lab.sensor_height_variant import HeightVariant


class HeightVariantTests(unittest.TestCase):
    def test_saved_variants_replay_all_rows_without_physics_and_only_change_height(self):
        configure_cpu(7,threads=1);model,_=load(ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt',ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt')
        for split,folder in (('validation','sensor-height-selection-evidence'),('evaluation','sensor-height-qualification-evidence')):
            with np.load(ROOT/'docs/phase-11/sensor-recording-cohort-evidence'/f'{split}.npz',allow_pickle=False) as a:data={k:a[k] for k in a.files}
            indices=window_indices(data);outputs={}
            for mode in ('learned','geometric'):
                variant=HeightVariant(model,mode)
                with np.load(ROOT/'docs/phase-11'/folder/f'{split}-{mode}.npz',allow_pickle=False) as a:saved={k:a[k] for k in a.files}
                result=[]
                for start in range(0,len(indices),512):
                    stop=min(start+512,len(indices));h,actions,present=gather(data,indices[start:stop])
                    with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')),patch('kessel_training.wm_state.pack',side_effect=AssertionError('state oracle')):
                        p=variant.predict(history_observations(h),actions,present)
                    for key in saved:np.testing.assert_allclose(p[key],saved[key][start:stop],rtol=1e-5,atol=1e-5)
                    result.append(p['observation'])
                outputs[mode]=np.concatenate(result)
            np.testing.assert_array_equal(outputs['learned'][:,:15],outputs['geometric'][:,:15])
            np.testing.assert_array_equal(outputs['learned'][:,40:65],outputs['geometric'][:,40:65])
