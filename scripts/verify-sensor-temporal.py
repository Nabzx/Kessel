"""Verify temporal sensor lineage, frozen completion, scores and unresolved gates."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import statistics
import zipfile

ROOT = Path(__file__).resolve().parents[1]
A = ROOT/"docs/phase-11/sensor-temporal-evidence"
D = ROOT/"docs/phase-11/sensor-temporal-completion-evidence"
OLD = ROOT/"docs/phase-11/sensor-repair-evidence"


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


repair = module("repair_check","scripts/verify-sensor-repair.py")
sensor = repair.sensor; base = repair.base; numeric = repair.numeric; KEYS = repair.KEYS
METHODS = ("temporal","previous_repair","geometry_baseline","persistence")


def failed_capsule():
    r = json.loads((A/"report.json").read_text()); plan = r["plan"]
    assert plan == json.loads((A/"plan.json").read_text()) and not r["complete"]
    assert r["errors"] == ["KeyError: 'observation'"] and r["budget_stop"] is None
    assert r["cost"]["counts"] == {"updates":5500,"physical_queries":0,"policy_queries":0} and r["cost"]["wall_s"] <= 240
    for name,digest in json.loads((A/"files.json").read_text()).items(): assert base.sha((ROOT/name).read_bytes()) == digest
    for name,digest in plan["inputs"].items(): assert base.sha((ROOT/name).read_bytes()) == digest
    with zipfile.ZipFile(A/"source.zip") as z:
        assert set(z.namelist()) == set(plan["files"])
        for name,digest in plan["files"].items(): assert base.sha(z.read(name)) == base.sha((ROOT/name).read_bytes()) == digest
    return r


def training(r):
    original = json.loads((OLD/"report.json").read_text()); data = {k:[] for k in KEYS}; meta = []; offset = 0
    for split in ("train","validation","evaluation"):
        chunk = numeric.npz(OLD/f"{split}.npz",KEYS); prefix = len(meta)
        for key in KEYS: data[key].extend([x+prefix for x in chunk[key]] if key == "recording_id" else chunk[key])
        for e in original["datasets"][split]["episodes"]:
            meta.append({**e,"id":e["id"]+prefix,"start":e["start"]+offset,"stop":e["stop"]+offset,"temporal_source_split":split})
        offset += len(chunk["action"])
    assert meta == r["datasets"]["train"]["episodes"] and len(meta) == len({e["recording_id"] for e in meta}) == 222
    assert len(data["action"]) == r["datasets"]["train"]["rows"] == 49039
    assert not {19012,19013}&{e["seed"] for e in meta}
    indices = numeric.npz(A/"train-windows.npz",("indices",))["indices"]; check_windows(data,indices)
    fitted = json.loads((A/"training.json").read_text())
    assert fitted["updates"] == 5500 and not fitted["privileged_inputs"] and fitted["physical_queries"] == 0
    main = {e["id"] for e in meta if e["id"]%5 != 0}; confidence = {e["id"] for e in meta if e["id"]%5 == 0}
    assert set(fitted["main_episode_ids"]) == main and set(fitted["confidence_episode_ids"]) == confidence and not main&confidence
    assert main|confidence == set(range(222))
    assert [m["seed"] for m in fitted["members"]] == [101,211,307]
    for member in fitted["members"]:
        assert len(member["episode_draws"]) == len(main) and set(member["episode_draws"]) <= main
        assert [h["update"] for h in member["history"]] == list(range(1,1501))
        assert all(math.isfinite(v) for h in member["history"] for v in h.values())
    assert [h["update"] for h in fitted["confidence_history"]] == list(range(1,1001))
    assert all(math.isfinite(h["loss"]) for h in fitted["confidence_history"])
    old_prediction = numeric.npz(A/"train-base.npz",("observation",))["observation"]
    residual = [y[8]-p[8] for y,p,i in zip(data["next_observation"],old_prediction,data["recording_id"]) if i in main]
    numeric.close(max(statistics.pstdev(residual),1),fitted["load_scale"])
    assert fitted["training_dataset_sha256"] == r["datasets"]["train"]["logical_sha256"]
    return data,meta


def check_windows(data,indices):
    assert len(indices) == len(data["action"])
    for i,row in enumerate(indices):
        expected = [i]; alive = True
        for lag in range(1,6):
            j = i-lag
            valid = alive and j >= 0 and data["recording_id"][j] == data["recording_id"][i] and data["history_present"][j+1]
            valid = valid and abs(data["observation"][i][13]-data["observation"][j][13]-lag*.1) <= 1e-7
            valid = valid and data["previous_observation"][j+1] == data["observation"][j]
            expected.append(j if valid else -1); alive = bool(valid)
        assert row == expected


def lineage(directory,r,split,planned,seen,bases,missing_tail):
    data = numeric.npz(directory/f"{split}.npz",KEYS); records = [c for c in r["recordings"] if c["split"] == split]
    info = r["datasets"][split]; expected_seed = 19012 if split == "validation" else 19013
    assert len(records) == len(planned) == len(info["episodes"]) == 13
    offset = skipped = 0
    with zipfile.ZipFile(directory/"recordings.zip") as z, zipfile.ZipFile(ROOT/"docs/phase-11/working-policy-refit-evidence/trajectories.zip") as original:
        for i,(case,meta,job) in enumerate(zip(records,info["episodes"],planned)):
            raw = z.read(case["member"]); assert base.sha(raw) == case["sha256"]
            header,*rows = [json.loads(line) for line in gzip.decompress(raw).splitlines()]
            assert header == case["header"] and header["source_kind"] == "recorded_synthetic"
            assert header["source_member"] == job["trace"] and header["source_sha256"] == job["sha256"]
            assert header["recording_id"] not in seen; seen.add(header["recording_id"])
            assert header["source_case"]["seed"] == job["seed"] == expected_seed and expected_seed not in bases
            source_raw = original.read(job["trace"]); assert base.sha(source_raw) == job["sha256"]
            frames = json.loads(gzip.decompress(source_raw))["frames"]
            missing = int("observation" not in frames[-1])
            if missing:
                assert missing_tail and "action" not in frames[-1]; frames = frames[:-1]
            assert all("observation" in f for f in frames)
            assert case.get("omitted_missing_terminal_observations",0) == missing
            partial = int(len(frames) > 2 and frames[-1]["observation"]["proprio"][13]-frames[-2]["observation"]["proprio"][13] < .09)
            assert case["omitted_partial_terminal_snapshots"] == partial and len(rows) == len(frames)-partial
            values = [sensor.observation(row,header) for row in rows]
            assert meta["start"] == offset and meta["id"] == i
            for j,row in enumerate(rows):
                packet = row["observation_packet"]
                assert packet["sequence"] == j and row["applied_action"] == frames[j].get("action")
                assert all(packet["channels"][n]["values"] == frames[j]["observation"][n] for n in packet["channels"])
                if j == len(rows)-1: continue
                contiguous = .09 <= rows[j+1]["use_time_s"]-row["use_time_s"] <= .11
                if row["applied_action"] is None or not contiguous: skipped += 1; continue
                past = j > 0 and .09 <= row["use_time_s"]-rows[j-1]["use_time_s"] <= .11 and rows[j-1]["applied_action"] is not None
                expected = dict(observation=values[j],action=row["applied_action"],previous_observation=values[j-1] if past else [0]*65,
                    previous_action=rows[j-1]["applied_action"] if past else [0]*4,history_present=past,next_observation=values[j+1],recording_id=i)
                for key,value in expected.items(): assert data[key][offset] == value,(split,i,j,key)
                offset += 1
            assert meta["stop"] == offset
    bases.add(expected_seed)
    assert offset == info["rows"] == len(data["action"]) and skipped == info["skipped_intervals"]
    assert repair.logical(directory/f"{split}.npz",info["episodes"]) == info["logical_sha256"]
    check_windows(data,numeric.npz(directory/f"{split}-windows.npz",("indices",))["indices"])
    return data


def load_predictions(directory,split,data):
    predictions = {}
    for name in METHODS:
        keys = ("observation","disagreement","input_usable","expected_errors") if name == "temporal" else ("observation","input_usable")
        predictions[name] = numeric.npz(directory/f"{split}-{name}.npz",keys)
    usable = [bool(x[12] == 1 and x[11] <= .2+1e-9 and sum(x[40:65]) >= 5) for x in data["observation"]]
    for name,p in predictions.items():
        assert p["input_usable"] == usable and len(p["observation"]) == len(data["action"])
    for score,errors in zip(predictions["temporal"]["disagreement"],predictions["temporal"]["expected_errors"]):
        assert len(errors) == 4 and all(math.isfinite(v) and v >= 0 for v in errors) and math.isfinite(score) and score >= max(errors)-1e-8
    for i,(p,b) in enumerate(zip(predictions["temporal"]["observation"],predictions["previous_repair"]["observation"])):
        for j in [*range(8),*range(9,15),*range(40,65)]: assert math.isclose(p[j],b[j],abs_tol=1e-11,rel_tol=1e-12)
        x = data["observation"][i]; expected = x.copy(); expected[13] += .1
        assert predictions["persistence"]["observation"][i] == expected
        for j in [*range(15),*range(40,65)]: assert predictions["geometry_baseline"]["observation"][i][j] == b[j]
    return predictions


def comparison(data,meta,pred,selected):
    measured = repair.qualification(data,meta,pred["temporal"],selected,pred["persistence"],pred["geometry_baseline"])
    measured["common_rows"] = {n:sensor.metric(sensor.errors(data,p),selected) for n,p in pred.items()}
    return measured


def verify():
    failed = failed_capsule(); complete = base.capsule(D,current=True); p = complete["plan"]
    assert complete["cost"]["counts"] == {"updates":0,"physical_queries":0,"policy_queries":0} and complete["cost"]["wall_s"] <= 90
    assert p["preceding_artifacts"] == json.loads((A/"files.json").read_text())
    for path,digest in p["preceding_artifacts"].items(): assert base.sha((ROOT/path).read_bytes()) == digest
    assert not complete["runtime_admitted"] and not complete["privileged_inputs"] and complete["selection_before_evaluation"]
    assert base.sha((A/"sensor.pt").read_bytes()) == p["checkpoint_sha256"] == (A/"sensor.pt.sha256").read_text().strip()
    assert (A/"selection.json").read_bytes() == (D/"selection.json").read_bytes()
    assert base.sha((D/"selection.json").read_bytes()) == p["selection_sha256"]
    assert complete["selection"] == failed["selection"] and complete["calibration"] == failed["calibration"]
    assert p["held_out_recordings"] == failed["plan"]["held_out_recordings"]["evaluation"]
    train,meta = training(failed); seen = {e["recording_id"] for e in meta}; bases = {e["seed"] for e in meta}; del train
    results = {}; all_data = {}; all_predictions = {}
    for split,directory in (("validation",A),("evaluation",D)):
        r = failed if split == "validation" else complete
        data = lineage(directory,r,split,failed["plan"]["held_out_recordings"][split],seen,bases,split == "evaluation")
        pred = load_predictions(directory,split,data); usable = pred["temporal"]["input_usable"]
        if split == "validation":
            trades = []
            for q in (10,25,50,75,90,100):
                threshold = sensor.percentile([s for s,u in zip(pred["temporal"]["disagreement"],usable) if u],q)
                selected = [u and s <= threshold for u,s in zip(usable,pred["temporal"]["disagreement"])]
                m = comparison(data,r["datasets"][split]["episodes"],pred,selected)
                trades.append(dict(percentile=q,threshold=threshold,accepted=sum(selected),usable_coverage=m["usable_coverage"],
                    high_error_fraction=m["accepted"]["high_mean"],gate_passed=m["gate_passed"],families=m["families"]))
            repair.compare_nested(trades,failed["calibration"]["tradeoffs"])
            chosen = max((t for t in trades if t["gate_passed"]),key=lambda t:t["accepted"],default=None)
            threshold = chosen["threshold"] if chosen else None
            assert threshold == failed["selection"]["threshold"]
            assert failed["selection"]["chosen"] == ("temporal" if chosen else None)
        selected = [threshold is not None and u and s <= threshold for u,s in zip(usable,pred["temporal"]["disagreement"])]
        measured = comparison(data,r["datasets"][split]["episodes"],pred,selected)
        repair.compare_nested(measured,r["methods"][split]); results[split] = measured
        repair.compare_nested(repair.diagnostic(data,pred),r["diagnostics"][split])
        all_data[split] = data; all_predictions[split] = pred
    assert complete["selected_gate_passed"] == bool(complete["selection"]["chosen"] and results["evaluation"]["gate_passed"])
    assert complete["methods"]["validation"] == failed["methods"]["validation"]
    assert complete["selection"]["validation_dataset_sha256"] == failed["datasets"]["validation"]["logical_sha256"]
    for directory,cap in ((A,64),(D,32)):
        assert sum((ROOT/n).stat().st_size for n in json.loads((directory/"files.json").read_text())) <= cap*1024**2
    verify_diagnosis()
    previous = results["evaluation"]["raw"]
    old_error = sensor.metric(sensor.errors(all_data["evaluation"],all_predictions["evaluation"]["previous_repair"]))
    print(f"Temporal sensor: 222 consumed training recordings, 26 disjoint historical holdouts; raw high errors {old_error['high_mean']:.4%} -> {previous['high_mean']:.4%}; strict qualification {complete['selected_gate_passed']}; frozen tail completion verified")


def verify_diagnosis():
    directory = ROOT/"docs/phase-11/sensor-temporal-diagnosis-evidence"; r = base.capsule(directory,current=True)
    assert r["cost"]["counts"] == {"updates":0,"physical_queries":0,"policy_queries":0} and r["cost"]["wall_s"] <= 90
    for path,digest in r["plan"]["inputs"].items(): assert base.sha((ROOT/path).read_bytes()) == digest
    for split in ("validation","evaluation"):
        data = numeric.npz(OLD/f"{split}.npz",KEYS)
        check_windows(data,numeric.npz(directory/f"{split}-windows.npz",("indices",))["indices"])
        preds = {n:numeric.npz(directory/f"{split}-{n}.npz",("observation",)) for n in ("previous_repair","temporal_nearest","temporal_weighted")}
        expected = repair.diagnostic(data,preds)
        for key,value in expected.items(): repair.compare_nested(value,r["splits"][split][key])


if __name__ == "__main__": verify()
