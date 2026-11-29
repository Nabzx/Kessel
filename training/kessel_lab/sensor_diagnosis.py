"""Bounded diagnosis using only consumed recordings, saved predictions and actions."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from .runtime import ROOT
from .sensor_study import measurements, metric
from .study_tools import Budget, begin, seal, sha

D = ROOT/"docs/phase-11/sensor-diagnosis-evidence"
SOURCE = ROOT/"docs/phase-11/sensor-forecast-v2-evidence"


def baselines(data):
    x = data["observation"]; prev = data["previous_observation"]; history = data["history_present"]
    persistence = x.copy(); persistence[:,13] += .1
    causal = persistence.copy(); causal[:,:2] += .1*x[:,4,None]*x[:,[3,2]]
    causal[:,4] = np.clip(x[:,4]+np.where(history,x[:,4]-prev[:,4],0),-1.5,2)
    causal[:,8] = np.clip(x[:,8]+np.where(history,x[:,8]-prev[:,8],0),0,3500)
    return {"persistence":{"observation":persistence},"causal_extrapolation":{"observation":causal}}


def diagnose(data,predictions):
    x = data["observation"]; prev = data["previous_observation"]; y = data["next_observation"]
    masks = {"all":np.ones(len(x),dtype=bool),"moving":abs(x[:,4]) > .1,"near_stationary":abs(x[:,4]) <= .1,
        "loading_target_diagnostic":y[:,8]-x[:,8] > 10,"unloading_target_diagnostic":y[:,8]-x[:,8] < -10,
        "current_range_missing":x[:,40:65].sum(axis=1) < 5,"target_range_missing":y[:,40:65].sum(axis=1) < 5,
        "previous_load_increase_observable":data["history_present"]&(x[:,8]-prev[:,8] > 10)}
    output = {}
    for name,prediction in predictions.items():
        errors = measurements(data,prediction)
        components = {k:errors[k] > limit for k,limit in (("position",.05),("speed",.05),("carried",50),("height",.05))}
        output[name] = {"metrics":{k:metric(data,prediction,mask) for k,mask in masks.items()},
            "component_counts":{regime:{k:int((mask&v).sum()) for k,v in components.items()} for regime,mask in masks.items()}}
    return output


def execute():
    configure_cpu(7,threads=1); budget = Budget(60,updates=0,physical_queries=0)
    names = ["training/kessel_lab/"+n+".py" for n in ("sensor_diagnosis","sensor_study","sensor_model")]
    files = ["train.npz","validation.npz","evaluation.npz","validation-predictions.npz","evaluation-predictions.npz","report.json","training.json"]
    plan = begin(D,"docs/adr/0091-sensor-repair-diagnosis.md",names,{"kind":"consumed-sensor-diagnosis-v1","inputs":{str((SOURCE/n).relative_to(ROOT)):sha((SOURCE/n).read_bytes()) for n in files}})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"splits":{},"runtime_admitted":False}
    try:
        source_report = json.loads((SOURCE/"report.json").read_text())
        for split in ("validation","evaluation"):
            budget.check()
            with np.load(SOURCE/f"{split}.npz",allow_pickle=False) as arrays: data = {k:arrays[k] for k in arrays.files}
            with np.load(SOURCE/f"{split}-predictions.npz",allow_pickle=False) as arrays: saved = {k:arrays[k] for k in arrays.files}
            predictions = {"saved_mlp":saved,**baselines(data)}; result = diagnose(data,predictions)
            threshold = source_report["calibration"]["threshold"]
            accepted = saved["input_usable"]&(saved["disagreement"] <= threshold)
            result["saved_gate"] = {"coverage":float(accepted.mean()),"accepted":metric(data,saved,accepted),"rejected":metric(data,saved,~accepted)}
            result["families"] = []
            for family in sorted({e["family"] for e in source_report["datasets"][split]["episodes"]}):
                ids = [e["id"] for e in source_report["datasets"][split]["episodes"] if e["family"] == family]
                mask = np.isin(data["recording_id"],ids)
                result["families"].append({"family":family,"metrics":{name:metric(data,pred,mask) for name,pred in predictions.items()}})
            r["splits"][split] = result
        budget.check(); r["complete"] = True
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r)
    print("sensor diagnosis",r["complete"],r["errors"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
