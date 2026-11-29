"""One predeclared residual repair; select on validation before reading held-out sensors."""
import gzip
import json
from types import SimpleNamespace
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT
from .sensor_model import load as load_old
from .sensor_records import from_episode, parse, pairs
from .sensor_repair_model import fit, save, load, prior_predict
from .sensor_study import predict, measurements, metric
from .study_tools import Budget, begin, seal, sha, write

D = ROOT/"docs/phase-11/sensor-repair-evidence"
OLD = ROOT/"docs/phase-11/sensor-forecast-v2-evidence"
RECORDS = ROOT/"docs/phase-11/structured-dynamics-evidence"


def training_data():
    source = json.loads((OLD/"report.json").read_text()); chunks = []; episodes = []; offset = 0
    for split in ("train","validation","evaluation"):
        with np.load(OLD/f"{split}.npz",allow_pickle=False) as arrays: data = {k:arrays[k] for k in arrays.files}
        count = len(episodes); data["recording_id"] = data["recording_id"]+count
        for e in source["datasets"][split]["episodes"]:
            episodes.append({**e,"id":e["id"]+count,"start":e["start"]+offset,"stop":e["stop"]+offset,"consumed_source_split":split})
        offset += len(data["action"]); chunks.append(data)
    return {k:np.concatenate([c[k] for c in chunks]) for k in chunks[0]},episodes


def selection_metadata():
    source = json.loads((RECORDS/"report.json").read_text()); result = {}
    for split,seed in (("validation",19022),("evaluation",19023)):
        cases = [c for c in source["collection"] if c["seed"] == seed and c["trace"].startswith(split+"-working-")]
        if len(cases) != 13 or len({c["family"] for c in cases}) != 13: raise ValueError("fixed thirteen-family cohort absent")
        result[split] = cases
    return result


def convert(split,cases,archive,seen_ids,training_bases,budget):
    collected = []; records = []
    with zipfile.ZipFile(RECORDS/"trajectories.zip") as source:
        for case in cases:
            budget.check(); raw = source.read(case["trace"])
            if sha(raw) != case["sha256"]: raise ValueError("recorded held-out trace changed")
            episode = json.loads(gzip.decompress(raw))
            if episode["scenario"]["seed"] in training_bases: raise ValueError("training base in holdout")
            converted = from_episode(episode,archive=str((RECORDS/"trajectories.zip").relative_to(ROOT)),member=case["trace"],source_sha256=sha(raw))
            header,rows,stats = parse(converted)
            if header["recording_id"] in seen_ids: raise ValueError("recording identity overlap")
            seen_ids.add(header["recording_id"]); collected.append((header,rows))
            name = split+"-"+header["recording_id"]+".jsonl.gz"; archive.writestr(name,converted)
            records.append({"split":split,"member":name,"sha256":sha(converted),"header":header,"stats":stats,"omitted_partial_terminal_snapshots":len(episode["frames"])-len(rows)})
    data,metadata,skipped = pairs(collected)
    return data,metadata,skipped,records


def calibrate(data,pred):
    errors = measurements(data,pred); usable = pred["input_usable"]; tradeoffs = []
    if usable.any():
        for q in (10,25,50,75,90,100):
            threshold = float(np.percentile(pred["disagreement"][usable],q)); accepted = usable&(pred["disagreement"] <= threshold)
            tradeoffs.append({"percentile":q,"threshold":threshold,"accepted":int(accepted.sum()),"coverage":float(accepted.mean()),
                "usable_coverage":float(accepted.sum()/usable.sum()),"high_error_fraction":float(errors["high"][accepted].mean())})
    eligible = [t for t in tradeoffs if t["accepted"] >= 100 and t["usable_coverage"] >= .5 and t["high_error_fraction"] <= .1]
    chosen = max(eligible,key=lambda t:t["coverage"],default=None)
    return {"split":"validation","threshold":chosen["threshold"] if chosen else None,"tradeoffs":tradeoffs}


def accepted(pred,threshold):
    return pred["input_usable"]&(pred["disagreement"] <= threshold) if threshold is not None else np.zeros(len(pred["input_usable"]),dtype=bool)


def qualify(data,episodes,pred,selected,persistence,prior):
    a = metric(data,pred,selected); baseline = metric(data,persistence,selected); common_prior = metric(data,prior,selected)
    benefit = any(a[k] is not None and baseline[k] and a[k] <= .9*baseline[k] for k in ("speed_mean","height_mean"))
    learned = bool(a["high_mean"] is not None and common_prior["high_mean"] is not None and common_prior["high_mean"] > 0 and a["high_mean"] <= .95*common_prior["high_mean"])
    families = []
    for family in sorted({e["family"] for e in episodes}):
        ids = [e["id"] for e in episodes if e["family"] == family]; group = np.isin(data["recording_id"],ids)
        usable = int((group&pred["input_usable"]).sum()); measured = metric(data,pred,group&selected)
        supported = bool(usable and measured["rows"] >= 20 and measured["high_mean"] <= .1)
        families.append({"family":family,"usable_rows":usable,"accepted":measured,"supported":supported})
    p = pred["observation"]
    finite = bool(np.isfinite(p).all() and (p[:,15:40] >= 0).all() and ((p[:,40:65] >= 0)&(p[:,40:65] <= 1)).all()
        and ((p[:,4] >= -1.5)&(p[:,4] <= 2)).all() and ((p[:,8] >= 0)&(p[:,8] <= 3500)).all())
    usable_count = int(pred["input_usable"].sum()); coverage = float(selected.sum()/usable_count) if usable_count else 0.
    family_gate = all(f["supported"] for f in families if f["usable_rows"])
    passed = bool(finite and a["rows"] >= 100 and coverage >= .5 and a["high_mean"] <= .1 and benefit and family_gate)
    return {"raw":metric(data,pred),"accepted":a,"persistence_same_accepted":baseline,"prior_same_accepted":common_prior,
        "beats_persistence":bool(benefit),"learned_value_demonstrated":learned,"usable_rows":usable_count,"usable_coverage":coverage,
        "finite_bounds":finite,"families":families,"gate_passed":passed}


def forecasts(model,old,data):
    repaired = predict(model,data); prior = predict(SimpleNamespace(predict=prior_predict),data); previous = predict(old,data)
    persistence = {"observation":data["observation"].copy(),"disagreement":np.zeros(len(data["action"])),"input_usable":prior["input_usable"].copy()}
    persistence["observation"][:,13] += .1
    return {"repaired":repaired,"prior":prior,"old_mlp":previous,"persistence":persistence}


def execute():
    configure_cpu(7,threads=1); budget = Budget(240,updates=4500,physical_queries=0,policy_queries=0)
    cases = selection_metadata()
    paths = ["training/kessel_lab/"+n+".py" for n in ("sensor_repair_model","sensor_repair_study","sensor_model","sensor_records","sensor_study","observations","range_supervisor")]
    input_paths = [OLD/n for n in ("train.npz","validation.npz","evaluation.npz","report.json","sensor.pt")]+[RECORDS/n for n in ("report.json","trajectories.zip")]
    plan = begin(D,"docs/adr/0092-causal-sensor-residual-repair.md",paths,{"kind":"causal-sensor-residual-repair-v1",
        "inputs":{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in input_paths},"held_out_recordings":cases,"historical_recordings_not_globally_fresh":True,"field_recordings":False})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"recordings":[],"datasets":{},"runtime_admitted":False,"privileged_inputs":False,"methods":{}}
    try:
        train,tm = training_data(); write_archive(D/"train.npz",train)
        r["datasets"]["train"] = {"rows":len(train["action"]),"episodes":tm,"logical_sha256":logical_hash(train,tm)}
        ids = {e["recording_id"] for e in tm}; bases = {e["seed"] for e in tm}
        if len(ids) != len(tm) or bases&{19022,19023}: raise ValueError("training split overlap")
        model,training = fit(train,tm,budget); training["training_dataset_sha256"] = logical_hash(train,tm)
        save(D/"sensor.pt",model,training); write(D/"training.json",training)
        model,_ = load(D/"sensor.pt"); old,_ = load_old(OLD/"sensor.pt")
        with zipfile.ZipFile(D/"recordings.zip","w",compression=zipfile.ZIP_STORED) as archive:
            # Final sensor values are opened only after validation selection is persisted.
            for split in ("validation","evaluation"):
                if split == "evaluation" and not (D/"selection.json").exists(): raise AssertionError("selection must precede holdout sensors")
                data,meta,skipped,records = convert(split,cases[split],archive,ids,bases,budget); bases |= {e["seed"] for e in meta}
                r["recordings"] += records; write_archive(D/f"{split}.npz",data)
                r["datasets"][split] = {"rows":len(data["action"]),"episodes":meta,"skipped_intervals":skipped,"logical_sha256":logical_hash(data,meta)}
                prediction = forecasts(model,old,data)
                for name,values in prediction.items(): write_archive(D/f"{split}-{name}.npz",values)
                if split == "validation":
                    calibration = calibrate(data,prediction["repaired"]); r["calibration"] = calibration
                threshold = r["calibration"]["threshold"]; selection = accepted(prediction["repaired"],threshold)
                measured = {"repaired":qualify(data,meta,prediction["repaired"],selection,prediction["persistence"],prediction["prior"]),
                    "prior":qualify(data,meta,prediction["prior"],prediction["prior"]["input_usable"],prediction["persistence"],prediction["prior"])}
                measured["common_rows"] = {name:metric(data,pred,selection) for name,pred in prediction.items()}
                r["methods"][split] = measured
                if split == "validation":
                    m = measured["repaired"]; chosen = "repaired" if m["gate_passed"] and m["learned_value_demonstrated"] else "prior" if measured["prior"]["gate_passed"] else None
                    decision = {"chosen":chosen,"validation_dataset_sha256":logical_hash(data,meta),"checkpoint_sha256":sha((D/"sensor.pt").read_bytes()),"threshold":threshold,
                        "rule":"repaired if validation gates and learned value pass, otherwise passing prior, otherwise neither"}
                    write(D/"selection.json",decision); r["selection"] = decision
                print("sensor repair",split,"rows",len(data["action"]),"repaired gate",measured["repaired"]["gate_passed"],"prior gate",measured["prior"]["gate_passed"],flush=True)
        chosen = r["selection"]["chosen"]
        r["selected_gate_passed"] = bool(chosen and r["methods"]["evaluation"][chosen]["gate_passed"])
        r["learned_value_demonstrated"] = bool(chosen == "repaired" and r["methods"]["evaluation"]["repaired"]["learned_value_demonstrated"])
        r["selection_before_evaluation"] = True
        budget.check()
        if sum(p.stat().st_size for p in D.rglob("*") if p.is_file()) > 64*1024**2: raise TimeoutError("artifact_cap")
        r["complete"] = True
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r)
    print("sensor repair result",r["complete"],r.get("selection"),r.get("selected_gate_passed"),r["errors"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
