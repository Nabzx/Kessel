import copy
import json
import unittest
from unittest.mock import patch

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_lab.runtime import ROOT
from kessel_lab.qualified_sensor_admission import EVIDENCE,checkpoint_hashes,validate_qualification,load_qualification,load_model
from kessel_lab.qualified_sensor_stream import SensorStream,canonical,measure
from kessel_lab.sensor_model import observations


class QualifiedStreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_cpu(7,threads=1); cls.report = json.loads((EVIDENCE/'report.json').read_text())
        cls.receipt = validate_qualification(cls.report,checkpoint_hashes()); cls.model = load_model(cls.receipt)
        with np.load(EVIDENCE/'evaluation.npz',allow_pickle=False) as a: cls.data = {k:a[k] for k in a.files}
        with np.load(EVIDENCE/'evaluation-mixture.npz',allow_pickle=False) as a: cls.saved = {k:a[k] for k in a.files}

    def issue(self,stream,obs=None,action=None,**context):
        return stream.issue(obs if obs is not None else observations(self.data['observation'][:1].copy()),action if action is not None else self.data['action'][:1],
            **{**dict(family='nominal',source='learned_linear',pattern=None,initial_supported=True,decision=0),**context})

    def test_full_receipt_and_corrupt_scope_or_weights(self):
        receipt = load_qualification(); self.assertTrue(receipt['gate_passed']); self.assertEqual(len(receipt['supported_families']),12)
        for field,value in (('gate_passed',False),('complete',False),('errors',['failed']),('budget_stop','cap'),('privileged_inputs',True)):
            r = copy.deepcopy(self.report); r[field] = value
            with self.assertRaises(ValueError): validate_qualification(r,checkpoint_hashes())
        hashes = checkpoint_hashes(); hashes['checkpoint_sha256'] = '0'*64
        with self.assertRaises(ValueError): validate_qualification(self.report,hashes)
        r = copy.deepcopy(self.report); r['supported_families'] = []
        with self.assertRaises(ValueError): validate_qualification(r,checkpoint_hashes())

    def test_streaming_matches_every_complete_usable_qualified_pair_without_oracles(self):
        calls = accepted = 0
        with patch('kessel_training.environment.LoaderEnv.step',side_effect=AssertionError('physics oracle')),patch('kessel_training.wm_state.pack',side_effect=AssertionError('state oracle')):
            for e in self.report['dataset']['episodes']:
                stream = SensorStream(self.model,self.receipt)
                for i in range(e['start'],e['stop']):
                    obs = observations(self.data['observation'][i:i+1]); f = self.issue(stream,obs,self.data['action'][i:i+1],family=e['family'],decision=i-e['start'])
                    usable = bool(self.saved['input_usable'][i]); self.assertEqual(f['available'],usable)
                    self.assertLessEqual(len(stream.history),6); self.assertEqual(f['history_samples'],min(i-e['start']+1,6))
                    if not usable:
                        self.assertFalse(f['accepted']); self.assertIsNone(f['observation']); continue
                    o = f['observation']; q = np.r_[o['proprio'],np.asarray(o['local_height_m']).ravel(),np.asarray(o['range_valid_probability']).ravel()]
                    np.testing.assert_allclose(q,self.saved['observation'][i],rtol=1e-5,atol=1e-5)
                    self.assertAlmostEqual(f['disagreement'],float(self.saved['disagreement'][i]),places=5)
                    self.assertEqual(f['accepted'],bool(self.saved['disagreement'][i]<=self.receipt['threshold'])); accepted += f['accepted']
                    self.assertFalse(f['influences_action']); self.assertFalse(f['privileged_inputs'])
                calls += stream.model_calls
        self.assertEqual(calls,int(self.saved['input_usable'].sum())); self.assertEqual(accepted,self.report['result']['accepted']['rows'])

    def test_disabled_scope_missing_range_and_invalid_inputs_refuse_without_fabricating_predictions(self):
        off = SensorStream(None,self.receipt,enabled=False); self.assertEqual(self.issue(off)['refusal_reason'],'disabled'); self.assertEqual(off.model_calls,0)
        for context in (dict(source='reference'),dict(pattern='recovery'),dict(family='prepared_no_progress'),dict(initial_supported=False)):
            stream = SensorStream(self.model,self.receipt); f = self.issue(stream,**context)
            self.assertEqual(f['refusal_reason'],'outside_recorded_scope'); self.assertEqual(stream.model_calls,0); self.assertIsNone(f['observation'])
        stream = SensorStream(self.model,self.receipt); obs = observations(self.data['observation'][:1].copy()); obs['range_valid'].fill(0)
        self.assertEqual(self.issue(stream,obs)['refusal_reason'],'range_unavailable'); self.assertEqual(len(stream.history),1)
        bad = observations(self.data['observation'][:1].copy()); bad['proprio'][0,0] = np.nan
        self.assertEqual(self.issue(stream,bad)['refusal_reason'],'invalid_input'); self.assertEqual(len(stream.history),0)
        obs = observations(self.data['observation'][:1].copy()); obs['state'] = np.zeros((1,102))
        self.assertEqual(self.issue(stream,obs)['refusal_reason'],'invalid_input')

    def test_model_failure_and_nonfinite_output_are_withheld(self):
        with patch.object(self.model,'predict',side_effect=RuntimeError('unavailable')):
            f = self.issue(SensorStream(self.model,self.receipt)); self.assertEqual(f['refusal_reason'],'model_error'); self.assertIsNone(f['observation'])
        original = self.model.predict
        def invalid(*args):
            p = original(*args); p['observation'][0,8] = np.nan; return p
        with patch.object(self.model,'predict',side_effect=invalid):
            f = self.issue(SensorStream(self.model,self.receipt)); self.assertEqual(f['refusal_reason'],'invalid_output'); self.assertFalse(f['accepted'])

    def test_history_resets_and_model_cannot_mutate_control_arrays(self):
        obs = observations(self.data['observation'][:1].copy()); action = self.data['action'][:1].copy(); before = copy.deepcopy(obs); original_action = action.copy(); original = self.model.predict
        def mutate(history,actions,present):
            history['proprio'][0,0,8] = 123; actions[0,0,0] = -.9; return original(history,actions,present)
        stream = SensorStream(self.model,self.receipt)
        with patch.object(self.model,'predict',side_effect=mutate): self.issue(stream,obs,action)
        for k in obs: np.testing.assert_array_equal(obs[k],before[k])
        np.testing.assert_array_equal(action,original_action); np.testing.assert_array_equal(stream.history[0][0],canonical(before))
        self.assertEqual(self.issue(stream,obs,action)['refusal_reason'],'invalid_input'); self.assertEqual(len(stream.history),0)
        self.issue(stream,obs,action); later = copy.deepcopy(obs); later['proprio'][0,13] += .3
        f = self.issue(stream,later,action); self.assertEqual(f['history_reset'],'noncontiguous'); self.assertEqual(f['history_samples'],1)
        self.assertEqual(len(SensorStream(self.model,self.receipt).history),0)

    def test_measures_received_sensors_and_withholds_partial_horizon(self):
        stream = SensorStream(self.model,self.receipt); f = self.issue(stream); issued = f['accepted']; target = observations(self.data['next_observation'][:1].copy())
        measure(f,target); self.assertEqual(f['comparison_scope'],'next_received_numeric_observation'); self.assertIsNotNone(f['measured_error'])
        target['proprio'][0,13] = f['produced_at_s']+.06
        measure(f,target); self.assertEqual(f['comparison_scope'],'partial_interval_outside_sensor_horizon'); self.assertIsNone(f['measured_error']); self.assertEqual(f['accepted'],issued)


if __name__=='__main__': unittest.main()
