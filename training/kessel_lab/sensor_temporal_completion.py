"""Finish the frozen temporal comparison after a state-only terminal display tail."""
import copy
import gzip
import json
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT
from .sensor_records import from_episode, parse, pairs
from .sensor_temporal_model import load
from .sensor_temporal_study import prepared_data, predictions, comparison, OLD, RECORDS
from .sensor_diagnosis import diagnose
from .study_tools import Budget, begin, seal, sha, write

PRECEDING = ROOT/"docs/phase-11/sensor-temporal-evidence"
D = ROOT/"docs/phase-11/sensor-temporal-completion-evidence"


def available_frames(episode):
    frames = episode["frames"]; omitted = 0
    if frames and "observation" not in frames[-1]:
        if "action" in frames[-1]: raise ValueError("missing terminal observation accompanies a command")
        frames = frames[:-1]; omitted = 1
    if any("observation" not in f for f in frames): raise ValueError("missing interior observation")
    return {**episode,"frames":frames},omitted


def execute():
    configure_cpu(7,threads=1); budget = Budget(90,updates=0,physical_queries=0,policy_queries=0)
    previous = json.loads((PRECEDING/"report.json").read_text()); manifest = json.loads((PRECEDING/"files.json").read_text())
    for name,digest in manifest.items():
        if sha((ROOT/name).read_bytes()) != digest: raise ValueError("preceding temporal artifact changed")
    if previous["complete"] or previous["errors"] != ["KeyError: 'observation'"] or previous["cost"]["counts"]["updates"] != 5500: raise ValueError("unexpected preceding failure")
    names = ["training/kessel_lab/"+n+".py" for n in ("sensor_temporal_completion","sensor_temporal_model","sensor_temporal_geometry","sensor_temporal_study","sensor_repair_model","sensor_model","sensor_records","sensor_study","sensor_repair_study","sensor_diagnosis")]
    plan = begin(D,"docs/adr/0095-temporal-recording-tail-completion.md",names,{"kind":"temporal-sensor-completion-v1","preceding_artifacts":manifest,
        "selection_sha256":sha((PRECEDING/"selection.json").read_bytes()),"checkpoint_sha256":sha((PRECEDING/"sensor.pt").read_bytes()),
        "source_archive_sha256":sha((RECORDS/"trajectories.zip").read_bytes()),"held_out_recordings":previous["plan"]["held_out_recordings"]["evaluation"]})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"datasets":copy.deepcopy(previous["datasets"]),"methods":copy.deepcopy(previous["methods"]),
        "calibration":previous["calibration"],"selection":previous["selection"],"recordings":[],"runtime_admitted":False,"privileged_inputs":False}
    try:
        selection_raw = (PRECEDING/"selection.json").read_bytes()
        if sha(selection_raw) != plan["selection_sha256"]: raise ValueError("selection changed")
        (D/"selection.json").write_bytes(selection_raw)
        model,_ = load(PRECEDING/"sensor.pt",OLD/"sensor.pt")
        collected = []; seen = {e["recording_id"] for d in previous["datasets"].values() for e in d["episodes"]}
        bases = {e["seed"] for d in previous["datasets"].values() for e in d["episodes"]}
        with zipfile.ZipFile(RECORDS/"trajectories.zip") as source, zipfile.ZipFile(D/"recordings.zip","w",compression=zipfile.ZIP_STORED) as archive:
            for case in plan["held_out_recordings"]:
                budget.check(); raw = source.read(case["trace"])
                if sha(raw) != case["sha256"]: raise ValueError("evaluation trace changed")
                original = json.loads(gzip.decompress(raw)); episode,omitted = available_frames(original)
                if episode["scenario"]["seed"] in bases: raise ValueError("completion split overlap")
                converted = from_episode(episode,archive=str((RECORDS/"trajectories.zip").relative_to(ROOT)),member=case["trace"],source_sha256=sha(raw))
                h,rows,stats = parse(converted)
                if h["recording_id"] in seen: raise ValueError("completion identity overlap")
                seen.add(h["recording_id"]); collected.append((h,rows)); name = h["recording_id"]+".jsonl.gz"; archive.writestr(name,converted)
                r["recordings"].append(dict(split="evaluation",member=name,sha256=sha(converted),header=h,stats=stats,
                    omitted_missing_terminal_observations=omitted,omitted_partial_terminal_snapshots=len(episode["frames"])-len(rows)))
        data,meta,skipped = pairs(collected); write_archive(D/"evaluation.npz",data)
        r["datasets"]["evaluation"] = dict(rows=len(data["action"]),episodes=meta,skipped_intervals=skipped,logical_sha256=logical_hash(data,meta))
        prepared,indices = prepared_data(data,model.base,budget); write_archive(D/"evaluation-windows.npz",{"indices":indices})
        pred = predictions(model,prepared,budget); threshold = r["selection"]["threshold"]
        selected = pred["input_usable"]&(pred["disagreement"] <= threshold) if threshold is not None else np.zeros(len(data["action"]),dtype=bool)
        measured,baselines = comparison(data,meta,pred,prepared,selected); r["methods"]["evaluation"] = measured
        for name,value in {"temporal":pred,**baselines}.items(): write_archive(D/f"evaluation-{name}.npz",{k:v for k,v in value.items() if isinstance(v,np.ndarray)})
        r["diagnostics"] = {"validation":previous["diagnostics"]["validation"],"evaluation":diagnose(data,{"temporal":pred,**baselines})}
        r["selected_gate_passed"] = bool(r["selection"]["chosen"] and measured["gate_passed"])
        r["selection_before_evaluation"] = True
        budget.check()
        if sum(p.stat().st_size for p in D.rglob("*") if p.is_file()) > 32*1024**2: raise TimeoutError("artifact_cap")
        r["complete"] = True
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r); print("temporal completion",r["complete"],r.get("selected_gate_passed"),r["errors"],r["budget_stop"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
