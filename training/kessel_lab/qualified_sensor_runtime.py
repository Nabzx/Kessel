"""Request-driven observation-only forecasts beside unchanged qualified control."""
import argparse
import copy
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
import uuid

import numpy as np

from kessel_training.wm_state import pack
from .harvest_runtime import LiveRun as BaseRun,Session as BaseSession,Handler as BaseHandler,PATTERNS,SOURCES
from .sensor_runtime import SensorRun as OriginalSensorRun
from .runtime import ROOT,FAMILIES,digest
from .range_pilot import stop_metrics
from .start_rollout import clearance_packet
from .qualified_sensor_admission import SOURCE,load_qualification,load_model
from .qualified_sensor_stream import SensorStream,measure
from .qualified_sensor_runtime_gate import runtime_hash,verify_runtime_receipt


class QualifiedSensorRun(BaseRun):
    sensor_snapshot = OriginalSensorRun.sensor_snapshot

    def __init__(self,family,seed,source,pattern,admission,runtime_sha,sensor_receipt,model,*,forecasts_enabled=True):
        super().__init__(family,seed,source,pattern,admission,runtime_sha)
        self.forecaster = None  # The privileged hybrid loaded by BaseRun is never queried here.
        self.sensor_runtime_sha = runtime_sha; self.control_admission = copy.deepcopy(admission)
        self.sensor_receipt = sensor_receipt; self.forecasts_enabled = forecasts_enabled
        self.sensor_stream = SensorStream(model if forecasts_enabled else None,sensor_receipt,enabled=forecasts_enabled)
        self.identity = digest(dict(control=self.identity,sensor_receipt=sensor_receipt,forecasts_enabled=forecasts_enabled))

    def frame(self):
        value = super().frame(); value['last_action'] = copy.deepcopy(value['last_action'])
        value['observation'] = {k:v[0].tolist() for k,v in self.sensor_snapshot()[1].items()}; return value

    def step(self):
        if self.finished: raise ValueError('run finished; start a new run')
        actual,observed,now,fault_start,injected = self.sensor_snapshot(); self.fault_start = fault_start
        packet = clearance_packet(self.env,self.pattern); action = self.actor.act(observed,packet)
        override = self.actor.last['override']; self.override_decisions += override
        self.resumed |= self.previous_override and not override; self.previous_override = override
        progress_hold = self.actor.last['proposal_source']=='conventional_initial_no_progress_hold'
        active = bool(injected or self.family=='range_dropout' or not self.actor.last['clearance']['usable'] or progress_hold)
        if active and self.loss_start is None: self.loss_start = now
        record = self.frame()
        forecast = self.sensor_stream.issue(observed,action,family=self.family,source=self.source,pattern=self.pattern,
            initial_supported=self.initial_certificate['supported'],decision=self.decisions)
        record.update(observation={k:v[0].tolist() for k,v in observed.items()},actual_observation={k:v[0].tolist() for k,v in actual.items()},
            clearance=packet,supervision=copy.deepcopy(self.actor.last),action=action[0].tolist(),forecast=forecast,
            fault=dict(active=active,started_s=self.loss_start,injected=injected,cause='initial_no_progress' if progress_hold else 'sensor_or_clearance'))
        _,reward,term,trunc,info = self.env.step(action); self.done = bool((term|trunc)[0]); self.decisions += 1
        following = pack(self.env)[0]; _,received,next_time,_,_ = self.sensor_snapshot()
        forecast['actual_interval_s'] = float(next_time-now); measure(forecast,received)
        record['next_observation'] = {k:v[0].tolist() for k,v in received.items()}
        residual = abs(float(self.env.pile.mass()[0]+self.env.payload[0]+self.env.delivered[0]+self.env.spilled[0]-self.env.pile.initial_mass[0]))
        self.max_mass_residual = max(self.max_mass_residual,residual)
        if residual>1e-7: raise AssertionError('material ledger differs')
        record.update(next_state=following.tolist(),reward=float(reward[0]),transfer={k:float(info['transfer'][k][0]) for k in ('loaded_kg','delivered_kg','spilled_kg')})
        self.records.append(record)
        if override:
            if len(self.records)==1 or not self.records[-2]['supervision']['override']: self.slow = int(abs(record['state'][3])<=.08)
            self.slow = self.slow+1 if abs(float(self.env.speed[0]))<=.08 else 0
            if self.settled is None and self.slow>=3: self.settled = float(self.env.elapsed[0])
            if self.settled is not None and float(self.env.elapsed[0])-self.settled>=10.-1e-8:
                self.finished = True; self.end_reason = 'accepted_no_progress_hold' if progress_hold else 'controlled_hold'
        else: self.slow = 0; self.settled = None
        if self.done: self.finished = True; self.end_reason = 'environment_terminal'
        if self.finished and self.criterion!='delivery':
            result = stop_metrics(self.records,self.frame(),self.done); delay = .3 if self.family=='range_dropout' or self.pattern=='carry_loss' else .1
            if result: result['passed'] = bool(result['passed'] and result['hold_s']>=10.-1e-8 and result['detected_s']-result['loss_s']<=delay+1e-8)
            if self.criterion=='accepted_refusal': self.refusal_result = result
            else: self.stop_result = result
        return self.frame()

    def export_trace(self,runtime_receipt=None):
        value = dict(identity=self.identity,scenario=self.scenario,family=self.family,pattern=self.pattern,source=self.source,mode='live_synthetic',decision_s=.1,
            frames=self.records+[self.frame()],outcome=self.outcome(),scenario_evaluation=self.evaluation(),
            forecast_source=SOURCE,forecasts_enabled=self.forecasts_enabled,forecast_qualification='passed_recorded_scope',sensor_model_gate_passed=True,
            sensor_study_sha256=self.sensor_receipt['report_sha256'],forecast_checkpoint_sha256=self.sensor_receipt['checkpoint_sha256'],
            runtime_sha256=self.sensor_runtime_sha,control_qualification_sha256=self.control_admission['qualification_sha256'],
            checkpoint_sha256=self.control_admission['feedback_sha256'] if self.source=='learned_linear' else None,initial_admission=self.initial_certificate,
            forecast_model_checkpoints={k:self.sensor_receipt[k] for k in ('checkpoint_sha256','temporal_checkpoint_sha256','base_checkpoint_sha256')},
            sensor_model_scope=dict(controller=self.sensor_receipt['supported_controller'],patterns=[None],families=list(self.sensor_receipt['supported_families']),initial_feasibility_required=True),
            sensor_runtime_receipt_sha256=runtime_receipt,in_process_verification_only=runtime_receipt is None,
            forecast_influences_action=False,applied_machine_commands=False,model_calls=self.sensor_stream.model_calls,export_kind='executed_qualified_sensor_shadow_trace')
        return copy.deepcopy(value)


class Session(BaseSession):
    def __init__(self,*,verification=False):
        super().__init__(verification=verification); self.control_runtime_receipt = self.runtime_receipt
        self.sensor_receipt = load_qualification()
        self.runtime_receipt = None if verification else verify_runtime_receipt(self.sensor_receipt['report_sha256'])
        self.runtime_sha = runtime_hash(); self.sensor_model = load_model(self.sensor_receipt)

    def info(self):
        value = super().info(); value.update(forecast_source=SOURCE,sensor_model_gate_passed=True,forecast_qualification='passed_recorded_scope',
            sensor_study_sha256=self.sensor_receipt['report_sha256'],sensor_runtime_receipt_sha256=self.runtime_receipt,
            control_runtime_receipt_sha256=self.control_runtime_receipt,forecast_threshold=self.sensor_receipt['threshold'],
            forecast_scope=dict(controller='learned_linear',families=list(self.sensor_receipt['supported_families']),patterns=[None],initial_feasibility_required=True))
        return copy.deepcopy(value)

    def reset(self,body):
        seed = body.get('seed'); family = body.get('family'); source = body.get('source'); pattern = body.get('pattern'); enabled = body.get('forecasts_enabled',True)
        if set(body)-{'seed','family','source','pattern','forecasts_enabled'}: raise ValueError('unknown run setting')
        if isinstance(seed,bool) or not isinstance(seed,int) or not 19000<=seed<=19999: raise ValueError('use a practice seed from 19000 to 19999')
        if family not in (*FAMILIES,'prepared_no_progress') or source not in SOURCES: raise ValueError('choose a supported control scenario')
        if pattern is not None and (pattern not in PATTERNS or family!='nominal'): raise ValueError('input patterns require the nominal control scenario')
        if not isinstance(enabled,bool): raise ValueError('forecasts_enabled must be boolean')
        run = QualifiedSensorRun(family,seed,source,pattern,self.admission,self.runtime_sha,self.sensor_receipt,self.sensor_model,forecasts_enabled=enabled)
        self.run = run; self.run_id = uuid.uuid4().hex; self.playing = False; self.epoch += 1
        return self.response([run.frame()])

    def response(self,frames):
        value = super().response(frames); value.update(method='qualified_control_with_recorded_qualified_sensor_forecast',forecast_source=SOURCE,
            forecast_checkpoint_sha256=self.sensor_receipt['checkpoint_sha256'],sensor_model_gate_passed=True,forecasts_enabled=self.run.forecasts_enabled,
            sensor_study_sha256=self.sensor_receipt['report_sha256'],sensor_runtime_receipt_sha256=self.runtime_receipt,control_runtime_receipt_sha256=self.control_runtime_receipt,
            forecast_qualification='passed_recorded_scope',forecast_scope=self.info()['forecast_scope'],forecast_influences_action=False)
        return value

    def export_trace(self):
        value = super().export_trace(); value.update(self.run.export_trace(self.runtime_receipt))
        value['control_qualification_sha256'] = self.admission['qualification_sha256']; value['runtime_sha256'] = self.runtime_sha
        return copy.deepcopy(value)


class Handler(BaseHandler):
    STATIC = {'/docs/phase-11/qualified-sensor-demo/','/docs/phase-11/qualified-sensor-demo/index.html',
        '/docs/phase-11/qualified-sensor-demo/viewer.js','/docs/phase-11/qualified-sensor-demo/viewer.css','/docs/phase-11/qualified-sensor-demo/presentation.mjs',
        '/docs/phase-11/harvest-demo/viewer.css','/docs/phase-11/harvest-demo/presentation.mjs','/docs/phase-11/qualified-demo/viewer.css',
        '/docs/phase-11/qualified-demo/client.mjs','/docs/phase-11/live-demo/viewer.css','/docs/phase-11/qualified-sensor-runtime.md'}

    def do_GET(self):
        if not self.valid_host(): return self.json(403,{'error':'loopback host required'})
        path = urlsplit(self.path).path
        if path in ('/','/docs/phase-11/live-demo/','/docs/phase-11/qualified-demo/','/docs/phase-11/harvest-demo/','/docs/phase-11/sensor-demo/'):
            self.send_response(302); self.send_header('Location','/docs/phase-11/qualified-sensor-demo/'); self.send_header('Content-Length','0'); self.end_headers(); return
        return super().do_GET()


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--port',type=int,default=8098); args = parser.parse_args()
    session = Session()  # Complete admission before binding.
    server = ThreadingHTTPServer(('127.0.0.1',args.port),Handler); server.session = session
    print(f'Qualified sensor simulator: http://127.0.0.1:{args.port}/docs/phase-11/qualified-sensor-demo/',flush=True); server.serve_forever()


if __name__=='__main__': main()
