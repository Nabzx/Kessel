"""Reconstruct causal sensor repair lineage, calibration, errors and failed gates."""
import ast
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics
import zipfile

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"docs/phase-11/sensor-repair-evidence"
OLD = ROOT/"docs/phase-11/sensor-forecast-v2-evidence"


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,ROOT/path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


sensor = module("sensor_evidence_check","scripts/verify-sensor-forecast.py")
base = sensor.base; numeric = sensor.numeric; KEYS = sensor.DATA_KEYS
METHODS = ("repaired","prior","old_mlp","persistence")


def logical(path,episodes):
    h = hashlib.sha256(json.dumps(episodes,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            raw = z.read(name); width = 2 if raw[6] == 1 else 4; start = 8+width
            size = int.from_bytes(raw[8:start],"little"); header = ast.literal_eval(raw[start:start+size].decode().strip())
            h.update(name[:-4].encode()); h.update(header["descr"].encode()); h.update(str(header["shape"]).encode()); h.update(raw[start+size:])
    return h.hexdigest()


def prior(data):
    values = []
    for x,p,present in zip(data["observation"],data["previous_observation"],data["history_present"]):
        q = x.copy(); q[0] += .1*x[4]*x[3]; q[1] += .1*x[4]*x[2]
        q[4] = max(-1.5,min(2,x[4]+(x[4]-p[4] if present else 0)))
        q[8] = max(0,min(3500,x[8]+(x[8]-p[8] if present else 0))); q[13] += .1
        values.append(q)
    return {"observation":values}


def bounds(pred):
    return all(all(math.isfinite(v) for v in p) and min(p[15:40]) >= 0 and all(0 <= v <= 1 for v in p[40:65])
        and -1.5 <= p[4] <= 2 and 0 <= p[8] <= 3500 for p in pred["observation"])


def qualification(data,meta,pred,chosen,persistence,conventional):
    errors = sensor.errors(data,pred); a = sensor.metric(errors,chosen)
    b = sensor.metric(sensor.errors(data,persistence),chosen); c = sensor.metric(sensor.errors(data,conventional),chosen)
    benefit = any(a[k] is not None and b[k] and a[k] <= .9*b[k] for k in ("speed_mean","height_mean"))
    learned = bool(a["high_mean"] is not None and c["high_mean"] and a["high_mean"] <= .95*c["high_mean"])
    families = []
    for family in sorted({e["family"] for e in meta}):
        ids = {e["id"] for e in meta if e["family"] == family}; group = [i in ids for i in data["recording_id"]]
        usable = sum(g and u for g,u in zip(group,pred["input_usable"]))
        measured = sensor.metric(errors,[g and s for g,s in zip(group,chosen)])
        supported = bool(usable and measured["rows"] >= 20 and measured["high_mean"] <= .1)
        families.append(dict(family=family,usable_rows=usable,accepted=measured,supported=supported))
    usable = sum(pred["input_usable"]); coverage = sum(chosen)/usable if usable else 0.
    finite = bounds(pred); family_gate = all(f["supported"] for f in families if f["usable_rows"])
    gate = bool(finite and a["rows"] >= 100 and coverage >= .5 and a["high_mean"] <= .1 and benefit and family_gate)
    return dict(raw=sensor.metric(errors),accepted=a,persistence_same_accepted=b,prior_same_accepted=c,beats_persistence=bool(benefit),
        learned_value_demonstrated=learned,usable_rows=usable,usable_coverage=coverage,finite_bounds=finite,families=families,gate_passed=gate)


def compare_nested(a,b):
    if isinstance(a,dict):
        assert set(a) == set(b),(set(a),set(b))
        for key,value in a.items(): compare_nested(value,b[key])
    elif isinstance(a,list):
        assert len(a) == len(b)
        for x,y in zip(a,b): compare_nested(x,y)
    elif isinstance(a,(float,int)) and not isinstance(a,bool): numeric.close(a,b)
    else: assert a == b,(a,b)


def training(r):
    data = numeric.npz(D/"train.npz",KEYS); old = json.loads((OLD/"report.json").read_text())
    offset = episode_count = 0; expected_meta = []
    for split in ("train","validation","evaluation"):
        previous = numeric.npz(OLD/f"{split}.npz",KEYS); count = len(previous["action"])
        for key in KEYS:
            expected = [v+episode_count for v in previous[key]] if key == "recording_id" else previous[key]
            assert data[key][offset:offset+count] == expected,(split,key)
        for e in old["datasets"][split]["episodes"]:
            expected_meta.append({**e,"id":e["id"]+episode_count,"start":e["start"]+offset,"stop":e["stop"]+offset,"consumed_source_split":split})
        offset += count; episode_count += len(old["datasets"][split]["episodes"])
    meta = r["datasets"]["train"]["episodes"]
    assert meta == expected_meta and offset == len(data["action"]) == r["datasets"]["train"]["rows"] == 42741
    assert len(meta) == len({e["recording_id"] for e in meta}) == 196 and not {e["seed"] for e in meta}&{19022,19023}
    assert logical(D/"train.npz",meta) == r["datasets"]["train"]["logical_sha256"]
    fitted = json.loads((D/"training.json").read_text()); p = prior(data)["observation"]
    floors = [.005,.005,.001,.001,.01,.001,.001,.001,1,.01,.01,.02,1,1,.01]
    scales = [max(statistics.pstdev(y[j]-x[j] for x,y in zip(p,data["next_observation"])),floors[j]) for j in range(15)]; scales[12:14] = [1,1]
    heights = [max(statistics.pstdev(y[j]-x[j] for x,y in zip(p,data["next_observation"])),.01) for j in range(15,40)]
    for a,b in zip(scales+heights,fitted["proprio_scale"]+fitted["height_scale"]): numeric.close(a,b)
    assert fitted["training_dataset_sha256"] == r["datasets"]["train"]["logical_sha256"]
    assert fitted["updates"] == 4500 and fitted["input_dimension"] == 139 and fitted["target_dimension"] == 65
    assert not fitted["privileged_inputs"] and fitted["simulator_queries"] == 0
    assert [m["seed"] for m in fitted["members"]] == [101,211,307]
    for member in fitted["members"]:
        assert len(member["episode_draws"]) == 196 and all(0 <= i < 196 for i in member["episode_draws"])
        assert [h["update"] for h in member["history"]] == list(range(1,1501))
        assert all(math.isfinite(v) for h in member["history"] for v in h.values())
    return {e["recording_id"] for e in meta},{e["seed"] for e in meta}


def recording_lineage(r,split,data,seen,bases):
    cases = [c for c in r["recordings"] if c["split"] == split]; info = r["datasets"][split]
    expected_seed = 19022 if split == "validation" else 19023
    assert len(cases) == len(info["episodes"]) == 13
    planned = r["plan"]["held_out_recordings"][split]
    assert len(planned) == 13 and len({c["family"] for c in planned}) == 13 and all(c["seed"] == expected_seed for c in planned)
    offset = skipped = 0
    with zipfile.ZipFile(D/"recordings.zip") as archive, zipfile.ZipFile(ROOT/"docs/phase-11/structured-dynamics-evidence/trajectories.zip") as original:
        for index,(case,meta,scheduled) in enumerate(zip(cases,info["episodes"],planned)):
            raw = archive.read(case["member"]); assert base.sha(raw) == case["sha256"]
            header,*rows = [json.loads(line) for line in gzip.decompress(raw).splitlines()]
            assert header == case["header"] and header["source_kind"] == "recorded_synthetic"
            assert header["source_member"] == scheduled["trace"] and header["source_sha256"] == scheduled["sha256"]
            assert header["recording_id"] not in seen; seen.add(header["recording_id"])
            assert header["source_case"]["seed"] == expected_seed and expected_seed not in bases
            source_raw = original.read(header["source_member"]); assert base.sha(source_raw) == header["source_sha256"]
            frames = json.loads(gzip.decompress(source_raw))["frames"]
            omit = int(len(frames) > 2 and frames[-1]["observation"]["proprio"][13]-frames[-2]["observation"]["proprio"][13] < .09)
            assert omit == case["omitted_partial_terminal_snapshots"] and len(rows) == len(frames)-omit
            values = [sensor.observation(row,header) for row in rows]
            assert meta["id"] == index and meta["start"] == offset and meta["recording_id"] == header["recording_id"]
            for i,row in enumerate(rows):
                f = frames[i]; packet = row["observation_packet"]
                assert packet["sequence"] == i and row["applied_action"] == f.get("action")
                assert all(packet["channels"][n]["values"] == f["observation"][n] for n in packet["channels"])
                if i == len(rows)-1: continue
                contiguous = .09 <= rows[i+1]["use_time_s"]-row["use_time_s"] <= .11
                if row["applied_action"] is None or not contiguous: skipped += 1; continue
                past = i > 0 and .09 <= row["use_time_s"]-rows[i-1]["use_time_s"] <= .11 and rows[i-1]["applied_action"] is not None
                expected = dict(observation=values[i],action=row["applied_action"],previous_observation=values[i-1] if past else [0]*65,
                    previous_action=rows[i-1]["applied_action"] if past else [0]*4,history_present=past,next_observation=values[i+1],recording_id=index)
                for key,value in expected.items(): assert data[key][offset] == value,(split,index,i,key)
                offset += 1
            assert meta["stop"] == offset
    bases.add(expected_seed)
    assert offset == len(data["action"]) == info["rows"] and skipped == info["skipped_intervals"]
    assert logical(D/f"{split}.npz",info["episodes"]) == info["logical_sha256"]


def verify_study():
    r = base.capsule(D,current=True); p = r["plan"]
    assert p["historical_recordings_not_globally_fresh"] and not p["field_recordings"] and not r["runtime_admitted"] and not r["privileged_inputs"]
    assert r["cost"]["counts"] == {"updates":4500,"physical_queries":0,"policy_queries":0} and r["cost"]["wall_s"] <= 240
    assert sum((ROOT/n).stat().st_size for n in json.loads((D/"files.json").read_text())) <= 64*1024**2
    for path,digest in p["inputs"].items(): assert base.sha((ROOT/path).read_bytes()) == digest
    assert (D/"sensor.pt.sha256").read_text().strip() == base.sha((D/"sensor.pt").read_bytes()) == r["selection"]["checkpoint_sha256"]
    seen,bases = training(r); results = {}; all_data = {}; all_predictions = {}
    with zipfile.ZipFile(D/"recordings.zip") as z: assert set(z.namelist()) == {c["member"] for c in r["recordings"]}
    for split in ("validation","evaluation"):
        data = numeric.npz(D/f"{split}.npz",KEYS); recording_lineage(r,split,data,seen,bases)
        predictions = {n:numeric.npz(D/f"{split}-{n}.npz",("observation","disagreement","input_usable")) for n in METHODS}
        usable = [bool(x[12] == 1 and x[11] <= .2+1e-9 and sum(x[40:65]) >= 5) for x in data["observation"]]
        for pred in predictions.values():
            assert pred["input_usable"] == usable and len(pred["observation"]) == len(data["action"])
            assert all(math.isfinite(v) and v >= 0 for v in pred["disagreement"])
        conventional = prior(data); assert conventional["observation"] == predictions["prior"]["observation"]
        persistence = [x.copy() for x in data["observation"]]
        for row in persistence: row[13] += .1
        assert predictions["persistence"]["observation"] == persistence
        if split == "validation":
            repaired = predictions["repaired"]; errors = sensor.errors(data,repaired); trades = []
            for q in (10,25,50,75,90,100):
                threshold = sensor.percentile([v for v,u in zip(repaired["disagreement"],usable) if u],q)
                accepted = [u and v <= threshold for u,v in zip(usable,repaired["disagreement"])]
                trades.append(dict(percentile=q,threshold=threshold,accepted=sum(accepted),coverage=sum(accepted)/len(accepted),
                    usable_coverage=sum(accepted)/sum(usable),high_error_fraction=sensor.metric(errors,accepted)["high_mean"]))
            compare_nested(trades,r["calibration"]["tradeoffs"])
            eligible = [t for t in trades if t["accepted"] >= 100 and t["usable_coverage"] >= .5 and t["high_error_fraction"] <= .1]
            chosen = max(eligible,key=lambda t:t["coverage"],default=None)
            threshold = chosen["threshold"] if chosen else None
            assert threshold == r["calibration"]["threshold"] == r["selection"]["threshold"]
        accepted = [threshold is not None and u and v <= threshold for u,v in zip(usable,predictions["repaired"]["disagreement"])]
        meta = r["datasets"][split]["episodes"]
        measured = {"repaired":qualification(data,meta,predictions["repaired"],accepted,predictions["persistence"],conventional),
            "prior":qualification(data,meta,predictions["prior"],usable,predictions["persistence"],conventional),
            "common_rows":{n:sensor.metric(sensor.errors(data,pred),accepted) for n,pred in predictions.items()}}
        compare_nested(measured,r["methods"][split]); results[split] = measured
        all_data[split] = data; all_predictions[split] = predictions
    m = results["validation"]["repaired"]
    choice = "repaired" if m["gate_passed"] and m["learned_value_demonstrated"] else "prior" if results["validation"]["prior"]["gate_passed"] else None
    assert choice == r["selection"]["chosen"] and r["selection"] == json.loads((D/"selection.json").read_text())
    assert r["selection"]["validation_dataset_sha256"] == r["datasets"]["validation"]["logical_sha256"]
    assert r["selection_before_evaluation"]
    assert r["selected_gate_passed"] == bool(choice and results["evaluation"][choice]["gate_passed"])
    assert r["learned_value_demonstrated"] == bool(choice == "repaired" and results["evaluation"]["repaired"]["learned_value_demonstrated"])
    return r,all_data,all_predictions


def diagnostic(data,predictions):
    x = data["observation"]; y = data["next_observation"]; previous = data["previous_observation"]
    masks = {"all":[True]*len(x),"moving":[abs(v[4]) > .1 for v in x],"near_stationary":[abs(v[4]) <= .1 for v in x],
        "loading_target_diagnostic":[b[8]-a[8] > 10 for a,b in zip(x,y)],"unloading_target_diagnostic":[b[8]-a[8] < -10 for a,b in zip(x,y)],
        "current_range_missing":[sum(v[40:65]) < 5 for v in x],"target_range_missing":[sum(v[40:65]) < 5 for v in y],
        "previous_load_increase_observable":[h and a[8]-b[8] > 10 for a,b,h in zip(x,previous,data["history_present"])]}
    result = {}
    for name,pred in predictions.items():
        errors = sensor.errors(data,pred)
        components = {k:[e[k] > bound for e in errors] for k,bound in (("position",.05),("speed",.05),("carried",50),("height",.05))}
        result[name] = {"metrics":{n:sensor.metric(errors,m) for n,m in masks.items()},
            "component_counts":{n:{k:sum(a and b for a,b in zip(m,v)) for k,v in components.items()} for n,m in masks.items()}}
    return result


def verify_diagnostics(r,data,predictions):
    old_diag = base.capsule(ROOT/"docs/phase-11/sensor-diagnosis-evidence",current=True)
    analysis = base.capsule(ROOT/"docs/phase-11/sensor-repair-analysis-evidence",current=True)
    for record in (old_diag,analysis):
        for path,digest in record["plan"]["inputs"].items(): assert base.sha((ROOT/path).read_bytes()) == digest
        assert record["cost"]["counts"] == {"updates":0,"physical_queries":0} and record["cost"]["wall_s"] <= 60
        assert not record["runtime_admitted"]
    assert analysis["plan"]["selection_unchanged"]
    for split in ("validation","evaluation"):
        with zipfile.ZipFile(OLD/f"{split}.npz") as z: assert set(z.namelist()) == {n+".npy" for n in KEYS}
        old_data = numeric.npz(OLD/f"{split}.npz",KEYS)
        saved = numeric.npz(OLD/f"{split}-predictions.npz",("observation","disagreement","input_usable"))
        persist = [x.copy() for x in old_data["observation"]]
        for row in persist: row[13] += .1
        old_predictions = dict(saved_mlp=saved,persistence={"observation":persist},causal_extrapolation=prior(old_data))
        expected = diagnostic(old_data,old_predictions)
        for key,value in expected.items(): compare_nested(value,old_diag["splits"][split][key])
        expected = diagnostic(data[split],predictions[split])
        for key,value in expected.items(): compare_nested(value,analysis["splits"][split][key])
        for family in analysis["splits"][split]["family_components"]:
            ids = {e["id"] for e in r["datasets"][split]["episodes"] if e["family"] == family["family"]}
            mask = [i in ids for i in data[split]["recording_id"]]
            for name,values in family["values"].items():
                errors = sensor.errors(data[split],predictions[split][name])
                sensor.compare(sensor.metric(errors,mask),values["metric"])
                for key,bound in (("position",.05),("speed",.05),("carried",50),("height",.05)):
                    assert sum(m and e[key] > bound for m,e in zip(mask,errors)) == values["components"][key]
    # The diagnostic percentile table must not silently replace the frozen threshold.
    for row in analysis["splits"]["validation"]["family_calibration_diagnostic"]:
        assert row["percentile"] in (10,25,50,75,90,100)
        trade = next(t for t in r["calibration"]["tradeoffs"] if t["percentile"] == row["percentile"])
        numeric.close(row["usable_coverage"],trade["usable_coverage"])
        pred = predictions["validation"]["repaired"]
        chosen = [u and s <= trade["threshold"] for u,s in zip(pred["input_usable"],pred["disagreement"])]
        q = qualification(data["validation"],r["datasets"]["validation"]["episodes"],pred,chosen,
            predictions["validation"]["persistence"],predictions["validation"]["prior"])
        failures = [dict(family=f["family"],accepted=f["accepted"]["rows"],high_error_fraction=f["accepted"]["high_mean"])
            for f in q["families"] if f["usable_rows"] and not f["supported"]]
        compare_nested(failures,row["failed_families"])


def verify():
    r,data,pred = verify_study(); verify_diagnostics(r,data,pred)
    a = r["methods"]["evaluation"]["common_rows"]
    print(f"Sensor repair: 196 consumed training recordings, 26 disjoint historical holdouts; common high errors {a['old_mlp']['high_mean']:.4%} -> {a['repaired']['high_mean']:.4%}; strict family qualification {r['selected_gate_passed']}; no runtime promotion")


if __name__ == "__main__": verify()
