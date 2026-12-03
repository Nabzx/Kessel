"""Require the current qualified-sensor wrapper's complete equivalence receipt."""
import importlib.util
import json

from .runtime import ROOT,digest
from .study_tools import sha

D = ROOT/'docs/phase-11/qualified-sensor-live-evidence'
SOURCES = tuple('training/kessel_lab/'+n+'.py' for n in ('qualified_sensor_admission','qualified_sensor_stream','qualified_sensor_runtime','qualified_sensor_runtime_gate','qualified_sensor_runtime_check'))


def runtime_hash(): return digest({p:sha((ROOT/p).read_bytes()) for p in SOURCES})


def validate_runtime(report,model_report_sha):
    if not report['complete'] or report['errors'] or report['budget_stop'] or len(report['cases'])!=20:
        raise ValueError('complete twenty-case sensor runtime equivalence required')
    if report['plan']['sensor_report_sha256']!=model_report_sha or report['plan']['runtime_sha256']!=runtime_hash():
        raise ValueError('runtime source or sensor qualification differs')
    if not report['sensor_model_gate_passed'] or report['model_assisted_actions']!=0 or report['machine_commands']:
        raise ValueError('recorded-qualified shadow forecasts and unchanged control required')
    if report['plan']['browsers_started']!=0 or report['plan']['sockets_bound']!=0:
        raise ValueError('in-process equivalence receipt required')
    for case in report['cases']:
        if not case['equivalent_to_saved_control'] or not case['toggles_equivalent'] or not case['evaluation']['passed'] or set(case['runs'])!={'off','on'}:
            raise ValueError('forecasts changed qualified control or a complete outcome')
    return True


def verify_runtime_receipt(model_report_sha):
    for path,expected in json.loads((D/'files.json').read_bytes()).items():
        if sha((ROOT/path).read_bytes())!=expected: raise ValueError('sensor runtime receipt changed')
    raw = (D/'report.json').read_bytes(); report = json.loads(raw); validate_runtime(report,model_report_sha)
    for path,expected in report['plan']['files'].items():
        if sha((ROOT/path).read_bytes())!=expected: raise ValueError('sensor runtime implementation changed: '+path)
    spec = importlib.util.spec_from_file_location('qualified_sensor_runtime_check',ROOT/'scripts/verify-qualified-sensor-runtime.py')
    verifier = importlib.util.module_from_spec(spec); spec.loader.exec_module(verifier); verifier.verify()
    return sha(raw)
