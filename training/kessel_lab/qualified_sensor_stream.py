"""Six-sample observation-only forecasts with bounded history and explicit refusals."""
from collections import deque
import math

import numpy as np

from .observations import adapt,CONTRACT
from .sensor_model import flatten
from .sensor_records import packet,flat
from .sensor_temporal_model import history_observations
from .qualified_sensor_admission import SOURCE

HEADER = dict(clock='synthetic-simulation-seconds',calibration='default-loader-numeric-v1',frame=CONTRACT['frame'],
    sensor_ids={k:'synthetic-'+k for k in ('proprio','local_height_m','range_valid')})


def canonical(observation):
    flatten(observation)  # Validate raw shapes/channels before constructing a packet.
    raw = {k:np.asarray(v,dtype=float)[0].tolist() for k,v in observation.items()}
    aligned,_ = adapt(packet(raw,0,HEADER),clock=HEADER['clock'],calibration=HEADER['calibration'],use_time_s=raw['proprio'][13])
    return flat(aligned)


def validated_output(result):
    q = np.asarray(result['observation'],dtype=float); score = np.asarray(result['disagreement'],dtype=float); errors = np.asarray(result['expected_errors'],dtype=float)
    if q.shape!=(1,65) or score.shape!=(1,) or errors.shape!=(1,4) or not all(np.isfinite(v).all() for v in (q,score,errors)):
        raise ValueError('finite one-sample forecast required')
    p = q[0]
    if score[0]<0 or (errors<0).any() or not -1.5<=p[4]<=2 or not 0<=p[8]<=3500 or p[11]<0 or not 0<=p[12]<=1 or not 0<=p[14]<=1 or (p[15:40]<0).any() or (p[40:65]<0).any() or (p[40:65]>1).any() or not math.isclose(float(np.linalg.norm(p[2:4])),1,abs_tol=1e-5):
        raise ValueError('sensor forecast outside recorded bounds')
    if result.get('source')!=SOURCE or result.get('privileged_inputs') is not False or np.asarray(result['input_usable']).shape!=(1,) or not bool(result['input_usable'][0]):
        raise ValueError('forecast source or usability differs')
    if not isinstance(result.get('known_priors'),(tuple,list)) or not all(isinstance(v,str) for v in result['known_priors']) or not isinstance(result.get('score_source'),str):
        raise ValueError('forecast provenance required')
    return p.copy(),float(score[0]),errors[0].tolist()


class SensorStream:
    def __init__(self,model,receipt,*,enabled=True):
        if not isinstance(enabled,bool): raise ValueError('forecast enabled must be boolean')
        if receipt.get('kind')!='qualified_sensor_forecast_receipt_v1' or not receipt.get('gate_passed') or receipt.get('source')!=SOURCE:
            raise ValueError('recorded-qualified sensor receipt required')
        if enabled and model is None: raise ValueError('enabled forecasts require a loaded model')
        self.model = model; self.receipt = receipt; self.enabled = enabled; self.history = deque(maxlen=6); self.model_calls = 0

    def issue(self,observation,action,*,family,source,pattern,initial_supported,decision):
        forecast = dict(source=SOURCE,enabled=self.enabled,available=False,accepted=False,refusal_reason=None,produced_at_s=None,for_decision=decision,
            nominal_horizon_s=.1,history_times_s=[],history_samples=0,history_reset=None,input_usable=False,context_supported=False,
            observation=None,render_pose=None,disagreement=None,threshold=self.receipt['threshold'],original_model_error_scores=None,
            model_gate_passed=True,privileged_inputs=False,influences_action=False,actual_interval_s=None,measured_error=None,comparison_scope='not_measured')
        try:
            current = canonical(observation); applied = np.asarray(action,dtype=float)
            if applied.shape!=(1,4) or not np.isfinite(applied).all() or (abs(applied)>1).any(): raise ValueError('normalised single action required')
            now = float(current[13]); forecast['produced_at_s'] = now
            if self.history:
                delta = now-float(self.history[0][0][13])
                if delta<=0: raise ValueError('duplicate or backwards sensor clock')
                if abs(delta-.1)>1e-7: self.history.clear(); forecast['history_reset'] = 'noncontiguous'
            self.history.appendleft((current.copy(),applied[0].copy()))
        except Exception as error:
            self.history.clear(); forecast.update(refusal_reason='invalid_input',history_reset='invalid_input',error_kind=type(error).__name__); return forecast
        forecast['history_times_s'] = [float(row[0][13]) for row in self.history]; forecast['history_samples'] = len(self.history)
        usable = bool(current[12]==1 and current[11]<=.2+1e-9 and current[40:65].sum()>=5); forecast['input_usable'] = usable
        context = bool(source==self.receipt['supported_controller'] and pattern is None and family in self.receipt['supported_families'] and initial_supported)
        forecast['context_supported'] = context
        if not self.enabled: forecast['refusal_reason'] = 'disabled'; return forecast
        if not usable: forecast['refusal_reason'] = 'range_unavailable'; return forecast
        if not context: forecast['refusal_reason'] = 'outside_recorded_scope'; return forecast
        history = np.zeros((1,6,65)); actions = np.zeros((1,6,4)); present = np.zeros((1,6),dtype=bool)
        for i,(obs,a) in enumerate(self.history): history[0,i] = obs; actions[0,i] = a; present[0,i] = True
        try:
            self.model_calls += 1; result = self.model.predict(history_observations(history),actions,present)
        except Exception as error:
            forecast.update(refusal_reason='model_error',error_kind=type(error).__name__); return forecast
        try:
            q,score,errors = validated_output(result)
            if abs(q[13]-(now+.1))>1e-7: raise ValueError('forecast clock differs from declared horizon')
        except Exception as error:
            forecast.update(refusal_reason='invalid_output',error_kind=type(error).__name__); return forecast
        forecast.update(available=True,accepted=score<=self.receipt['threshold'],disagreement=score,original_model_error_scores=errors,
            observation=dict(proprio=q[:15].tolist(),local_height_m=q[15:40].reshape(5,5).tolist(),range_valid_probability=q[40:65].reshape(5,5).tolist()),
            render_pose=[float(q[0]),float(q[1]),float(np.arctan2(q[2],q[3])),*q[4:8].tolist()],
            known_priors=list(result['known_priors']),score_source=result['score_source'])
        if not forecast['accepted']: forecast['refusal_reason'] = 'score_above_threshold'
        return forecast


def measure(forecast,next_observation):
    forecast['measured_error'] = None
    if not forecast['available']:
        forecast['comparison_scope'] = 'forecast_unavailable'; return
    try: target = canonical(next_observation)
    except Exception:
        forecast['comparison_scope'] = 'invalid_target'; return
    interval = float(target[13]-forecast['produced_at_s']); forecast['actual_interval_s'] = interval
    if abs(interval-.1)>1e-7:
        forecast['comparison_scope'] = 'partial_interval_outside_sensor_horizon'; return
    o = forecast['observation']; q = np.r_[o['proprio'],np.asarray(o['local_height_m']).ravel(),np.asarray(o['range_valid_probability']).ravel()]
    mask = target[40:65]; count = int(mask.sum()); height = float((abs(q[15:40]-target[15:40])*mask).sum()/count) if count else None
    position = float(np.linalg.norm(q[:2]-target[:2])); speed = float(abs(q[4]-target[4])); load = float(abs(q[8]-target[8]))
    forecast['measured_error'] = dict(position_m=position,speed_m_s=speed,carried_kg=load,valid_height_mae_m=height,target_valid_cells=count,
        validity_brier=float(((q[40:65]-mask)**2).mean()),freshness_brier=float((q[12]-target[12])**2),
        within_recorded_error_limits=bool(position<=.05 and speed<=.05 and load<=50 and (height is None or height<=.05)))
    forecast['comparison_scope'] = 'next_received_numeric_observation'
