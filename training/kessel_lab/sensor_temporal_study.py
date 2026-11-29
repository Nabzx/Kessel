"""Frozen temporal repair; family-aware validation precedes historical holdout access."""
import gzip
import json
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import write_archive, logical_hash
from .runtime import ROOT
from .sensor_records import from_episode, parse, pairs
from .sensor_repair_model import load as load_base
from .sensor_repair_study import qualify
from .sensor_temporal_geometry import window_indices, gather
from .sensor_temporal_model import prepare, fit, save, load
from .sensor_diagnosis import diagnose
from .study_tools import Budget, begin, seal, sha, write

OLD = ROOT/"docs/phase-11/sensor-repair-evidence"
RECORDS = ROOT/"docs/phase-11/working-policy-refit-evidence"
D = ROOT/"docs/phase-11/sensor-temporal-evidence"


def training_data():
    report = json.loads((OLD/"report.json").read_text()); chunks = []; meta = []; offset = 0
    for split in ("train","validation","evaluation"):
        with np.load(OLD/f"{split}.npz",allow_pickle=False) as a: data = {k:a[k] for k in a.files}
        prefix = len(meta); data["recording_id"] += prefix
        for e in report["datasets"][split]["episodes"]:
            meta.append({**e,"id":e["id"]+prefix,"start":e["start"]+offset,"stop":e["stop"]+offset,"temporal_source_split":split})
        offset += len(data["action"]); chunks.append(data)
    return {k:np.concatenate([c[k] for c in chunks]) for k in chunks[0]},meta


def prepared_data(data,base,budget):
    indices = window_indices(data); values = {k:[] for k in ("load","height","confidence","nearest","base","input_usable")}
    for start in range(0,len(indices),512):
        budget.check(); history,actions,present = gather(data,indices[start:start+512]); result = prepare(history,actions,present,base)
        for key in values: values[key].append(result[key])
    return {k:np.concatenate(v) for k,v in values.items()},indices


def predictions(model,prepared,budget):
    output = {k:[] for k in ("observation","disagreement","input_usable","expected_errors")}
    for start in range(0,len(prepared["base"]),512):
        budget.check(); result = model.predict_prepared({k:v[start:start+512] for k,v in prepared.items()})
        for key in output: output[key].append(result[key])
    return {k:np.concatenate(v) for k,v in output.items()}


def convert(split,cases,archive,seen,bases,budget):
    recordings = []; retained = []
    with zipfile.ZipFile(RECORDS/"trajectories.zip") as source:
        for case in cases:
            budget.check(); raw = source.read(case["trace"])
            if sha(raw) != case["sha256"]: raise ValueError("historical trace changed")
            episode = json.loads(gzip.decompress(raw))
            if episode["scenario"]["seed"] in bases: raise ValueError("temporal split base overlap")
            converted = from_episode(episode,archive=str((RECORDS/"trajectories.zip").relative_to(ROOT)),member=case["trace"],source_sha256=sha(raw))
            h,rows,stats = parse(converted)
            if h["recording_id"] in seen: raise ValueError("temporal recording overlap")
            seen.add(h["recording_id"]); recordings.append((h,rows)); name = split+"-"+h["recording_id"]+".jsonl.gz"; archive.writestr(name,converted)
            retained.append(dict(split=split,member=name,sha256=sha(converted),header=h,stats=stats,omitted_partial_terminal_snapshots=len(episode["frames"])-len(rows)))
    data,meta,skipped = pairs(recordings)
    return data,meta,skipped,retained


def comparison(data,meta,pred,prepared,selected):
    base = {"observation":prepared["base"],"input_usable":pred["input_usable"]}
    geometry = {"observation":prepared["base"].copy(),"input_usable":pred["input_usable"]}; geometry["observation"][:,15:40] = prepared["nearest"]
    persistence = {"observation":data["observation"].copy(),"input_usable":pred["input_usable"]}; persistence["observation"][:,13] += .1
    measured = qualify(data,meta,pred,selected,persistence,geometry)
    from .sensor_study import metric
    measured["common_rows"] = {n:metric(data,p,selected) for n,p in (("temporal",pred),("previous_repair",base),("geometry_baseline",geometry),("persistence",persistence))}
    return measured,{"previous_repair":base,"geometry_baseline":geometry,"persistence":persistence}


def calibrate(data,meta,pred,prepared):
    trades = []; usable = pred["input_usable"]
    if usable.any():
        for q in (10,25,50,75,90,100):
            threshold = float(np.percentile(pred["disagreement"][usable],q)); selected = usable&(pred["disagreement"] <= threshold)
            measured,_ = comparison(data,meta,pred,prepared,selected)
            trades.append({"percentile":q,"threshold":threshold,"accepted":int(selected.sum()),"usable_coverage":measured["usable_coverage"],
                "high_error_fraction":measured["accepted"]["high_mean"],"gate_passed":measured["gate_passed"],"families":measured["families"]})
    eligible = [t for t in trades if t["gate_passed"]]
    chosen = max(eligible,key=lambda t:t["accepted"],default=None)
    return {"threshold":chosen["threshold"] if chosen else None,"tradeoffs":trades,"split":"validation","family_aware":True}


def execute():
    configure_cpu(7,threads=1); budget = Budget(240,updates=5500,physical_queries=0,policy_queries=0)
    source_report = json.loads((RECORDS/"report.json").read_text())
    cases = {s:[c for c in source_report["collection"] if c["split"] == s and c["seed"] == seed] for s,seed in (("validation",19012),("evaluation",19013))}
    if any(len(v) != 13 or len({c["family"] for c in v}) != 13 for v in cases.values()): raise ValueError("fixed temporal cohort absent")
    inputs = [OLD/n for n in ("train.npz","validation.npz","evaluation.npz","report.json","sensor.pt")]+[RECORDS/n for n in ("report.json","trajectories.zip")]
    paths = ["training/kessel_lab/"+n+".py" for n in ("sensor_temporal_model","sensor_temporal_geometry","sensor_temporal_study","sensor_repair_model","sensor_repair_study","sensor_model","sensor_records","sensor_study","sensor_diagnosis")]
    plan = begin(D,"docs/adr/0094-temporal-height-and-load-repair.md",paths,{"kind":"temporal-sensor-repair-v1","inputs":{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in inputs},
        "held_out_recordings":cases,"historical_not_globally_fresh":True,"field_recordings":False})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"datasets":{},"recordings":[],"methods":{},"runtime_admitted":False,"privileged_inputs":False}
    try:
        data,meta = training_data(); bases = {e["seed"] for e in meta}; seen = {e["recording_id"] for e in meta}
        if bases&{19012,19013} or len(seen) != len(meta): raise ValueError("consumed training split overlap")
        r["datasets"]["train"] = {"rows":len(data["action"]),"episodes":meta,"logical_sha256":logical_hash(data,meta)}
        base,_ = load_base(OLD/"sensor.pt"); prepared,indices = prepared_data(data,base,budget)
        write_archive(D/"train-windows.npz",{"indices":indices}); write_archive(D/"train-base.npz",{"observation":prepared["base"]})
        model,training = fit(prepared,data["next_observation"],data["recording_id"],meta,budget,base)
        training["training_dataset_sha256"] = logical_hash(data,meta); save(D/"sensor.pt",model,training); write(D/"training.json",training)
        model,_ = load(D/"sensor.pt",OLD/"sensor.pt")
        del data,prepared
        with zipfile.ZipFile(D/"recordings.zip","w",compression=zipfile.ZIP_STORED) as archive:
            for split in ("validation","evaluation"):
                if split == "evaluation" and not (D/"selection.json").exists(): raise AssertionError("selection must precede evaluation sensors")
                data,meta,skipped,records = convert(split,cases[split],archive,seen,bases,budget); bases |= {e["seed"] for e in meta}; r["recordings"] += records
                r["datasets"][split] = {"rows":len(data["action"]),"episodes":meta,"skipped_intervals":skipped,"logical_sha256":logical_hash(data,meta)}
                write_archive(D/f"{split}.npz",data); prepared,indices = prepared_data(data,model.base,budget)
                write_archive(D/f"{split}-windows.npz",{"indices":indices}); pred = predictions(model,prepared,budget)
                if split == "validation": r["calibration"] = calibrate(data,meta,pred,prepared)
                threshold = r["calibration"]["threshold"]
                selected = pred["input_usable"]&(pred["disagreement"] <= threshold) if threshold is not None else np.zeros(len(data["action"]),dtype=bool)
                measured,baselines = comparison(data,meta,pred,prepared,selected); r["methods"][split] = measured
                for name,p in {"temporal":pred,**baselines}.items(): write_archive(D/f"{split}-{name}.npz",{k:v for k,v in p.items() if isinstance(v,np.ndarray)})
                r.setdefault("diagnostics",{})[split] = diagnose(data,{"temporal":pred,**baselines})
                if split == "validation":
                    decision = {"chosen":"temporal" if measured["gate_passed"] else None,"threshold":threshold,
                        "validation_dataset_sha256":logical_hash(data,meta),"checkpoint_sha256":sha((D/"sensor.pt").read_bytes()),"selection_rule":"highest family-passing validation coverage"}
                    write(D/"selection.json",decision); r["selection"] = decision
                print("temporal repair",split,"accepted",measured["accepted"]["rows"],"high",measured["accepted"]["high_mean"],"gate",measured["gate_passed"],flush=True)
        r["selected_gate_passed"] = bool(r["selection"]["chosen"] and r["methods"]["evaluation"]["gate_passed"])
        r["selection_before_evaluation"] = True; budget.check()
        if sum(p.stat().st_size for p in D.rglob("*") if p.is_file()) > 64*1024**2: raise TimeoutError("artifact_cap")
        r["complete"] = True
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r); print("temporal result",r["complete"],r.get("selected_gate_passed"),r["errors"],r["budget_stop"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
