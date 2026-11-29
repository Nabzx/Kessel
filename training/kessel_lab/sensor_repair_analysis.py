"""Post-study diagnostics only; never change frozen weights or acceptance rules."""
import json

import numpy as np

from kessel_training.policy import configure_cpu
from .runtime import ROOT
from .sensor_diagnosis import diagnose
from .sensor_study import measurements, metric
from .study_tools import Budget, begin, seal, sha

SOURCE = ROOT/"docs/phase-11/sensor-repair-evidence"
D = ROOT/"docs/phase-11/sensor-repair-analysis-evidence"


def execute():
    configure_cpu(7,threads=1); budget = Budget(60,updates=0,physical_queries=0)
    names = ["training/kessel_lab/"+n+".py" for n in ("sensor_repair_analysis","sensor_diagnosis","sensor_study")]
    manifest = json.loads((SOURCE/"files.json").read_text())
    for path,digest in manifest.items():
        if sha((ROOT/path).read_bytes()) != digest: raise ValueError("repair artifact changed")
    plan = begin(D,"docs/adr/0091-sensor-repair-diagnosis.md",names,{"kind":"sensor-repair-post-study-diagnosis-v1","inputs":manifest,"selection_unchanged":True})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"splits":{},"runtime_admitted":False}
    try:
        report = json.loads((SOURCE/"report.json").read_text())
        for split in ("validation","evaluation"):
            budget.check()
            with np.load(SOURCE/f"{split}.npz",allow_pickle=False) as arrays: data = {k:arrays[k] for k in arrays.files}
            predictions = {}
            for name in ("repaired","prior","old_mlp","persistence"):
                with np.load(SOURCE/f"{split}-{name}.npz",allow_pickle=False) as arrays: predictions[name] = {k:arrays[k] for k in arrays.files}
            result = diagnose(data,predictions); result["family_components"] = []
            for family in sorted({e["family"] for e in report["datasets"][split]["episodes"]}):
                ids = [e["id"] for e in report["datasets"][split]["episodes"] if e["family"] == family]; mask = np.isin(data["recording_id"],ids)
                values = {}
                for name,pred in predictions.items():
                    error = measurements(data,pred)
                    values[name] = {"metric":metric(data,pred,mask),"components":{k:int((mask&(error[k] > bound)).sum()) for k,bound in (("position",.05),("speed",.05),("carried",50),("height",.05))}}
                result["family_components"].append({"family":family,"values":values})
            if split == "validation":
                repaired = predictions["repaired"]; result["family_calibration_diagnostic"] = []
                for trade in report["calibration"]["tradeoffs"]:
                    accepted = repaired["input_usable"]&(repaired["disagreement"] <= trade["threshold"]); failed = []
                    for family in report["methods"][split]["repaired"]["families"]:
                        ids = [e["id"] for e in report["datasets"][split]["episodes"] if e["family"] == family["family"]]
                        mask = np.isin(data["recording_id"],ids)&accepted; score = metric(data,repaired,mask)
                        if family["usable_rows"] and (score["rows"] < 20 or score["high_mean"] > .1):
                            failed.append({"family":family["family"],"accepted":score["rows"],"high_error_fraction":score["high_mean"]})
                    result["family_calibration_diagnostic"].append({"percentile":trade["percentile"],"usable_coverage":trade["usable_coverage"],"failed_families":failed})
            r["splits"][split] = result
        budget.check(); r["complete"] = True
        if sum(p.stat().st_size for p in D.rglob("*") if p.is_file()) > 4*1024**2: raise TimeoutError("artifact_cap")
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r)
    print("repair analysis",r["complete"],r["errors"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
