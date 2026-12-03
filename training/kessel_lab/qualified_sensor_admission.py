"""Verify the finite recorded sensor qualification before loading its weights."""
import importlib.util
import json
import math

from .runtime import ROOT,FAMILIES
from .sensor_noise_model import load
from .study_tools import sha

EVIDENCE = ROOT/'docs/phase-11/sensor-noise-evaluation-evidence'
MODEL = ROOT/'docs/phase-11/sensor-noise-repair-evidence/load.pt'
TEMPORAL = ROOT/'docs/phase-11/sensor-temporal-evidence/sensor.pt'
BASE = ROOT/'docs/phase-11/sensor-repair-evidence/sensor.pt'
SOURCE = 'noise_balanced_causal_stability_load_mixture'


def checkpoint_hashes():
    return {k:sha(p.read_bytes()) for k,p in (('checkpoint_sha256',MODEL),('temporal_checkpoint_sha256',TEMPORAL),('base_checkpoint_sha256',BASE))}


def validate_qualification(report,hashes):
    if not report['complete'] or report['errors'] or report['budget_stop'] or not report['gate_passed'] or report['privileged_inputs']:
        raise ValueError('complete passing sensor qualification required')
    if report['plan']['kind']!='untouched-noise-balanced-evaluation-v1' or report['plan']['field_recordings'] or report['plan']['calibration_queries']!=0:
        raise ValueError('declared recorded synthetic qualification required')
    selection = report['plan']['selection']; threshold = selection['threshold']; result = report['result']
    if selection['chosen']!='noise_mixture' or isinstance(threshold,bool) or not isinstance(threshold,(int,float)) or not math.isfinite(threshold) or threshold<0:
        raise ValueError('finite frozen sensor threshold required')
    if any(selection[k]!=v for k,v in hashes.items()): raise ValueError('sensor checkpoint differs from qualification')
    if not result['gate_passed'] or not result['finite_bounds'] or not result['beats_persistence'] or result['accepted']['rows']<100 or result['accepted']['high_mean']>.1 or result['usable_coverage']<.5:
        raise ValueError('all recorded sensor gates required')
    supported = [f['family'] for f in result['families'] if f['supported']]
    if supported!=report['supported_families'] or set(supported)!=set(FAMILIES)-{'range_dropout'}:
        raise ValueError('matching complete usable-family scope required')
    for family in result['families']:
        if family['usable_rows'] and (not family['supported'] or family['accepted']['rows']<20 or family['accepted']['high_mean']>.1):
            raise ValueError('passing per-family sensor gate required')
    return dict(kind='qualified_sensor_forecast_receipt_v1',source=SOURCE,gate_passed=True,threshold=float(threshold),supported_families=supported,
        supported_controller='learned_linear',supported_pattern=None,initial_feasibility_required=True,source_kind='recorded_synthetic',
        added_learned_value_demonstrated=result['learned_value_demonstrated'],**hashes)


def load_qualification():
    spec = importlib.util.spec_from_file_location('qualified_sensor_evidence_check',ROOT/'scripts/verify-sensor-noise-repair.py')
    verifier = importlib.util.module_from_spec(spec); spec.loader.exec_module(verifier); checked = verifier.verify()
    raw = (EVIDENCE/'report.json').read_bytes(); report = json.loads(raw)
    if report!=checked: raise ValueError('sensor qualification changed during verification')
    receipt = validate_qualification(report,checkpoint_hashes()); receipt['report_sha256'] = sha(raw)
    receipt['selection_sha256'] = report['plan']['selection_sha256']
    return receipt


def load_model(receipt):
    expected = {k:receipt[k] for k in checkpoint_hashes()}
    if checkpoint_hashes()!=expected: raise ValueError('sensor weights changed after admission')
    model,_ = load(MODEL,TEMPORAL,BASE)
    if checkpoint_hashes()!=expected: raise ValueError('sensor weights changed while loading')
    return model
