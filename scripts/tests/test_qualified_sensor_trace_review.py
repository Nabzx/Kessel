"""Offline trace review must preserve misses, incomplete runs and weak lineage."""
import contextlib
import copy
import gzip
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('qualified_trace_review',ROOT/'scripts/review-qualified-sensor-trace.py')
REVIEW = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(REVIEW)


def encode(value): return json.dumps(value,allow_nan=False).encode()


class SensorTraceReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = REVIEW.load_context()
        cls.raw = REVIEW.saved_raw('00-on.json.gz',cls.context); cls.trace = REVIEW.decode(cls.raw)

    def review(self,value): return REVIEW.review(encode(value),self.context)

    def partial(self,decisions=1):
        value = copy.deepcopy(self.trace); value['frames'] = value['frames'][:decisions+1]
        final = value['frames'][-1]
        for key in ('action','next_state','next_observation','supervision','clearance','fault','transfer','reward','actual_observation'): final.pop(key,None)
        final['forecast'] = copy.deepcopy(value['frames'][-2]['forecast']) if decisions else None
        state = final['state']; outcome = value['outcome']; outcome.update(decisions=decisions,done=False,full_success=False,reason='',carried_kg=state[7],delivered_kg=state[8],spilled_kg=state[9],cycle_s=state[10])
        value['scenario_evaluation']['passed'] = None; value['model_calls'] = decisions
        value['playback'] = {'finished':False}; return value

    def test_exact_saved_bytes_and_semantic_copy_have_different_lineage(self):
        saved = REVIEW.review(self.raw,self.context); copied = self.review(self.trace)
        self.assertEqual(saved['lineage'],'exact_verified_capsule_member'); self.assertEqual(saved['saved_member'],'00-on.json.gz')
        self.assertEqual(copied['lineage'],'consistent_receipt_references_only'); self.assertIsNone(copied['saved_member'])
        self.assertIn('not authenticated',copied['authenticity']); self.assertFalse(copied['independent_physical_replay']); self.assertFalse(copied['field_validation'])
        self.assertEqual(saved['received_errors'],copied['received_errors'])

    def test_measured_misses_and_terminal_partials_remain_separate(self):
        result = self.review(self.trace)
        self.assertEqual(result['counts']['partial_withheld'],1); self.assertEqual(result['counts']['accepted_measured_high_error'],7)
        self.assertEqual(result['counts']['accepted_measured'],236); self.assertEqual(result['counts']['measured'],245)
        self.assertEqual(result['received_errors']['all_available']['speed_m_s']['count'],245)
        self.assertGreater(result['received_errors']['accepted_only']['speed_m_s']['maximum'],.05)

    def test_empty_and_paused_runs_do_not_become_failed_or_passed_qualification(self):
        for n in (0,1):
            result = self.review(self.partial(n)); self.assertFalse(result['finished']); self.assertIsNone(result['outcome']['passed_as_recorded'])
            self.assertEqual(result['counts']['decisions'],n)
        result = self.review(self.partial(0)); self.assertEqual(result['received_errors']['accepted_only']['carried_kg']['count'],0)
        self.assertIsNone(result['received_errors']['accepted_only']['carried_kg']['mean'])
        for passed in (False,True):
            bad = self.partial(0); bad['scenario_evaluation']['passed'] = passed
            with self.assertRaisesRegex(ValueError,'unfinished'): self.review(bad)

    def test_refusals_hold_outcomes_and_model_failures_are_distinct(self):
        context = self.context
        off = REVIEW.review(REVIEW.saved_raw('00-off.json.gz',context),context)
        self.assertEqual(off['model_calls'],0); self.assertEqual(off['counts']['available'],0); self.assertEqual(off['refusals'],{'disabled':246})
        hold = REVIEW.review(REVIEW.saved_raw('14-on.json.gz',context),context)
        self.assertTrue(hold['finished']); self.assertEqual(hold['outcome']['criterion'],'accepted_refusal'); self.assertFalse(hold['outcome']['full_success']); self.assertEqual(hold['outcome']['delivered_kg'],0)
        value = self.partial(); f = value['frames'][0]['forecast']
        f.update(available=False,accepted=False,refusal_reason='model_error',comparison_scope='forecast_unavailable')
        for k in ('observation','render_pose','disagreement','original_model_error_scores','measured_error'): f[k] = None
        value['frames'][-1]['forecast'] = copy.deepcopy(f)
        failure = self.review(value); self.assertEqual(failure['refusals'],{'model_error':1}); self.assertEqual(failure['model_calls'],1)
        with self.assertRaisesRegex(ValueError,'model call'): value['model_calls'] = 0; self.review(value)

    def test_corrupt_forecasts_and_receipt_references_are_rejected(self):
        mutations = (
            lambda v:v.update(runtime_sha256='0'*64),
            lambda v:v['forecast_model_checkpoints'].update(base_checkpoint_sha256='0'*64),
            lambda v:v.update(applied_machine_commands=True),
            lambda v:v['frames'][0]['forecast'].update(accepted=False),
            lambda v:v['frames'][0]['forecast']['history_times_s'].append(.1),
            lambda v:v['frames'][0]['forecast']['measured_error'].update(speed_m_s=0),
            lambda v:v['frames'][0]['forecast']['render_pose'].__setitem__(0,100),
            lambda v:v['frames'][0]['forecast'].update(threshold=.6),
            lambda v:v['frames'][0]['forecast'].update(privileged_inputs=True),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                bad = copy.deepcopy(self.trace); mutate(bad)
                with self.assertRaises(ValueError): self.review(bad)
        bad = copy.deepcopy(self.trace); bad['frames'][-2]['forecast']['measured_error'] = copy.deepcopy(bad['frames'][0]['forecast']['measured_error'])
        with self.assertRaisesRegex(ValueError,'partial interval'): self.review(bad)

    def test_corrupt_control_continuity_shapes_and_accounting_are_rejected(self):
        mutations = (
            lambda v:v['frames'][1]['state'].__setitem__(0,100),
            lambda v:v['frames'][0]['state'].__setitem__(7,100),
            lambda v:v['frames'][0]['action'].__setitem__(0,True),
            lambda v:v['frames'][0]['action'].__setitem__(0,1.1),
            lambda v:v['frames'][0]['observation']['range_valid'][0].__setitem__(0,.5),
            lambda v:v['frames'][0]['transfer'].update(delivered_kg=1),
            lambda v:v['outcome'].update(decisions=0),
            lambda v:v['frames'][0]['supervision']['applied_action'].__setitem__(0,.1),
            lambda v:v['frames'][-1]['forecast'].update(accepted=False),
            lambda v:v['frames'][-1]['last_action'].__setitem__(0,.1),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                bad = copy.deepcopy(self.trace); mutate(bad)
                with self.assertRaises(ValueError): self.review(bad)

    def test_strict_parser_paths_and_compression_bounds(self):
        for raw in (b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":Infinity}',b'{"a":1e400}',b'[]'):
            with self.assertRaises(ValueError): REVIEW.decode(raw)
        with self.assertRaisesRegex(ValueError,'inside'): REVIEW.local_path(ROOT.parent/'outside.json')
        with self.assertRaisesRegex(ValueError,'unknown saved'): REVIEW.saved_raw('../00-on.json.gz',self.context)
        with patch.object(REVIEW,'LIMIT',1024):
            with self.assertRaisesRegex(ValueError,'decoded trace exceeds'): REVIEW.decode(gzip.compress(b' '*1025))
            with self.assertRaisesRegex(ValueError,'trace exceeds'): REVIEW.decode(b' '*1025)
        too_many = copy.deepcopy(self.trace); too_many['frames'] = [{}]*1002
        with self.assertRaisesRegex(ValueError,'1001 frames'): self.review(too_many)
        with tempfile.TemporaryDirectory(dir=ROOT/'.local') as directory:
            link = Path(directory)/'escape'; link.symlink_to(ROOT.parent)
            with self.assertRaisesRegex(ValueError,'inside'): REVIEW.read_local(link/'outside.json')

    def test_admitted_exports_require_current_receipt_and_practice_seed(self):
        value = REVIEW.decode(REVIEW.saved_raw('13-on.json.gz',self.context)); value['in_process_verification_only'] = False
        value['sensor_runtime_receipt_sha256'] = self.context['runtime_receipt_sha256']
        self.assertEqual(self.review(value)['lineage'],'consistent_receipt_references_only')
        value['sensor_runtime_receipt_sha256'] = None
        with self.assertRaisesRegex(ValueError,'admission reference'): self.review(value)
        value['sensor_runtime_receipt_sha256'] = self.context['runtime_receipt_sha256']; value['scenario']['seed'] = 207419
        with self.assertRaisesRegex(ValueError,'practice range'): self.review(value)

    def test_cli_emits_one_json_and_refuses_bad_input_before_receipt_work(self):
        out,err = io.StringIO(),io.StringIO()
        with patch.object(REVIEW,'load_context',return_value=self.context),contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
            self.assertEqual(REVIEW.main(['--saved','00-on.json.gz']),0)
        self.assertEqual(json.loads(out.getvalue())['saved_member'],'00-on.json.gz'); self.assertEqual(err.getvalue(),'')
        with patch.object(REVIEW,'load_context') as load,contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(REVIEW.main(['--trace',str(ROOT.parent/'outside.json')]),1); load.assert_not_called()
        with patch.object(REVIEW,'load_context') as load,patch.object(REVIEW,'read_local',return_value=b'\x1f\x8b\x08\x00'+b'\x00'*6+b'\x07'),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(REVIEW.main(['--trace','.local/corrupt.json.gz']),1); load.assert_not_called()
        with patch.object(REVIEW,'load_context',return_value=self.context),contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(REVIEW.main(['--saved','../bad']),1)
        self.assertNotIn('torch',sys.modules); self.assertNotIn('kessel_lab.qualified_sensor_runtime',sys.modules)


if __name__=='__main__': unittest.main()
