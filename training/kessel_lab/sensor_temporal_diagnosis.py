"""Fixed consumed-data comparison of six-sample height/load priors."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import write_archive
from .runtime import ROOT
from .sensor_repair_model import load
from .sensor_study import predict, metric
from .sensor_diagnosis import diagnose
from .sensor_temporal_geometry import window_indices, gather, neighbours, load_trend
from .study_tools import Budget, begin, seal, sha

SOURCE = ROOT/"docs/phase-11/sensor-repair-evidence"
D = ROOT/"docs/phase-11/sensor-temporal-diagnosis-evidence"


def execute():
    configure_cpu(7,threads=1); budget = Budget(90,updates=0,physical_queries=0,policy_queries=0)
    inputs = [SOURCE/n for n in ("train.npz","validation.npz","evaluation.npz","report.json","sensor.pt")]
    names = ["training/kessel_lab/"+n+".py" for n in ("sensor_temporal_geometry","sensor_temporal_diagnosis","sensor_repair_model","sensor_model","sensor_diagnosis","sensor_study")]
    plan = begin(D,"docs/adr/0093-temporal-sensor-diagnosis.md",names,{"kind":"causal-temporal-diagnosis-v1","inputs":{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in inputs}})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"splits":{},"runtime_admitted":False}
    try:
        source_report = json.loads((SOURCE/"report.json").read_text()); model,_ = load(SOURCE/"sensor.pt")
        for split in ("train","validation","evaluation"):
            with np.load(SOURCE/f"{split}.npz",allow_pickle=False) as arrays: data = {k:arrays[k] for k in arrays.files}
            base = predict(model,data); indices = window_indices(data); write_archive(D/f"{split}-windows.npz",{"indices":indices})
            nearest = base["observation"].copy(); weighted = nearest.copy()
            distance = []; contrast = []; age = []
            for start in range(0,len(indices),512):
                budget.check(); stop = min(start+512,len(indices)); history,_,present = gather(data,indices[start:stop])
                local = neighbours(history,present,base["observation"][start:stop,:15]); cargo = load_trend(history,present)
                nearest[start:stop,15:40] = local["nearest"]; weighted[start:stop,15:40] = local["weighted"]
                nearest[start:stop,8] = weighted[start:stop,8] = cargo
                distance.extend(local["distance"][:,:,0].mean(axis=1)); contrast.extend(local["contrast"].mean(axis=1)); age.extend(local["age"][:,:,0].mean(axis=1))
            predictions = {"previous_repair":base,"temporal_nearest":{"observation":nearest},"temporal_weighted":{"observation":weighted}}
            if split != "train":
                for name,pred in predictions.items(): write_archive(D/f"{split}-{name}.npz",{"observation":pred["observation"]})
            result = diagnose(data,predictions); result["families"] = []
            for family in sorted({e["family"] for e in source_report["datasets"][split]["episodes"]}):
                ids = [e["id"] for e in source_report["datasets"][split]["episodes"] if e["family"] == family]; mask = np.isin(data["recording_id"],ids)
                result["families"].append({"family":family,"metrics":{n:metric(data,p,mask) for n,p in predictions.items()}})
            result["support"] = {"mean_nearest_distance_m":float(np.mean(distance)),"mean_contrast_m":float(np.mean(contrast)),"mean_age_decisions":float(np.mean(age))}
            r["splits"][split] = result
            print("temporal diagnosis",split,{n:metric(data,p)["high_mean"] for n,p in predictions.items()},flush=True)
        budget.check(); r["complete"] = True
        if sum(p.stat().st_size for p in D.rglob("*") if p.is_file()) > 16*1024**2: raise TimeoutError("artifact_cap")
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r)
    print("temporal diagnosis result",r["complete"],r["errors"],r["budget_stop"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
