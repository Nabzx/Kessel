import copy
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from kessel_lab.qualified_sensor_runtime import Session,QualifiedSensorRun,Handler,main


class QualifiedSensorRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.session = Session()

    def reset(self,**selection):
        return self.session.reset({'family':'nominal','seed':19020,'source':'learned_linear',**selection})

    def test_inference_is_observation_only_and_precedes_physics(self):
        s = self.session; self.reset(); events = []; inputs = []; model = s.sensor_model.predict; physical = s.run.env.step
        def predict(history,actions,present):
            events.append('forecast'); inputs.append(copy.deepcopy(history))
            self.assertEqual(set(history),{'proprio','local_height_m','range_valid'}); self.assertEqual(history['proprio'].shape,(1,6,15))
            return model(history,actions,present)
        def step(action): events.append('physics'); return physical(action)
        with patch.object(s.sensor_model,'predict',side_effect=predict),patch.object(s.run.env,'step',side_effect=step):
            for _ in range(2): s.step({'run_id':s.run_id,'after':s.run.decisions})
        self.assertEqual(events,['forecast','physics','forecast','physics'])
        np.testing.assert_array_equal(inputs[1]['proprio'][0,1],inputs[0]['proprio'][0,0])
        self.assertTrue(s.response([])['sensor_model_gate_passed']); self.assertFalse(s.response([])['forecast_influences_action'])
        self.assertEqual(s.run.records[0]['next_observation'],s.run.records[1]['observation'])

    def test_forecast_failure_does_not_change_control_or_stop_execution(self):
        s = self.session; args = ('nominal',19020,'learned_linear',None,s.admission,s.runtime_sha,s.sensor_receipt,s.sensor_model)
        off = QualifiedSensorRun(*args,forecasts_enabled=False); failed = QualifiedSensorRun(*args,forecasts_enabled=True)
        with patch.object(s.sensor_model,'predict',side_effect=RuntimeError('model unavailable')):
            for _ in range(2):
                off.step(); failed.step()
                for key in ('action','state','next_state','observation','supervision','transfer'): self.assertEqual(off.records[-1][key],failed.records[-1][key])
                self.assertEqual(failed.records[-1]['forecast']['refusal_reason'],'model_error')
        self.assertEqual(off.sensor_stream.model_calls,0); self.assertEqual(failed.decisions,2)

    def test_stale_settings_and_new_run_history(self):
        s = self.session; old = self.reset(); s.step({'run_id':s.run_id,'after':0})
        for changes in ({'forecasts_enabled':1},{'state':[0]*102},{'family':'low','seed':19025},{'pattern':'carry_loss','family':'low'}):
            with self.assertRaises(ValueError): self.reset(**changes)
            self.assertEqual(old['run_id'],s.run_id)
        with self.assertRaises(ValueError): s.step({'run_id':s.run_id,'after':0})
        new = self.reset(forecasts_enabled=False); self.assertNotEqual(new['run_id'],old['run_id']); self.assertEqual(len(s.run.sensor_stream.history),0)
        self.assertFalse(new['forecasts_enabled']); play = s.play({'run_id':s.run_id,'after':0}); s.pause({'run_id':s.run_id})
        with self.assertRaises(ValueError): s.step({'run_id':s.run_id,'after':0,'automatic':True,'playback_epoch':play['playback']['epoch']})
        self.assertEqual(s.run.decisions,0)

    def test_exports_are_isolated_and_include_received_targets_and_scope(self):
        s = self.session; self.reset(); s.step({'run_id':s.run_id,'after':0}); trace = s.export_trace()
        self.assertEqual(trace['export_kind'],'executed_qualified_sensor_shadow_trace'); self.assertFalse(trace['forecast_influences_action'])
        self.assertFalse(trace['in_process_verification_only']); self.assertTrue(trace['sensor_runtime_receipt_sha256'])
        self.assertEqual(trace['frames'][0]['next_observation'],trace['frames'][-1]['observation']); self.assertIn('forecast_model_checkpoints',trace)
        trace['frames'][0]['action'][0] = 42; trace['frames'][-1]['last_action'][0] = 43; trace['initial_admission']['supported'] = False
        trace['frames'][0]['forecast']['observation']['proprio'][0] = 999
        self.assertNotIn(s.run.records[0]['action'][0],(42,43)); self.assertTrue(s.run.initial_certificate['supported'])
        self.assertNotEqual(s.run.records[0]['forecast']['observation']['proprio'][0],999)
        json.dumps(s.export_trace(),allow_nan=False)

    def test_http_guards_without_binding_and_startup_admission_before_binding(self):
        s = self.session; self.reset()
        def request(path,body=None,origin='http://127.0.0.1:8098'):
            h = Handler.__new__(Handler); output = []; raw = json.dumps(body or {}).encode()
            h.path = path; h.server = SimpleNamespace(server_port=8098,session=s); h.rfile = io.BytesIO(raw)
            h.headers = {'Host':'127.0.0.1:8098','Origin':origin,'Content-Type':'application/json','Content-Length':str(len(raw))}
            h.json = lambda status,value:output.append((status,value)); (h.do_GET if body is None else h.do_POST)(); return output[0]
        self.assertTrue(request('/api/info')[1]['sensor_model_gate_passed'])
        self.assertEqual(request('/api/step',{'run_id':s.run_id,'after':0},origin='https://example.com')[0],403)
        self.assertEqual(request('/training/kessel_lab/qualified_sensor_admission.py')[0],404)
        with patch('sys.argv',['qualified_sensor_runtime']),patch('kessel_lab.qualified_sensor_runtime.Session',side_effect=ValueError('missing receipt')),patch('kessel_lab.qualified_sensor_runtime.ThreadingHTTPServer') as server:
            with self.assertRaises(ValueError): main()
            server.assert_not_called()


if __name__=='__main__': unittest.main()
