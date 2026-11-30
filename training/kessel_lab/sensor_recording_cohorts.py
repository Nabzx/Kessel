"""Pre-prediction structural coverage audit of fixed historical sensor cohorts."""
import gzip
import json
import zipfile

import numpy as np

from kessel_training.policy import configure_cpu
from kessel_training.wm_data import logical_hash, write_archive
from .runtime import ROOT, FAMILIES
from .sensor_records import from_episode, parse, pairs
from .study_tools import Budget, begin, seal, sha

D = ROOT/"docs/phase-11/sensor-recording-cohort-evidence"
PREVIOUS = ("sensor-forecast-v2-evidence","sensor-repair-evidence","sensor-temporal-evidence","sensor-temporal-completion-evidence")


def metadata_jobs():
    jobs = {"validation":[],"evaluation":[]}
    collection = ROOT/"docs/phase-11/collection-coverage-evidence"; working = ROOT/"docs/phase-11/working-policy-refit-evidence"; shift = ROOT/"docs/phase-11/shift-evidence"
    report = json.loads((collection/"report.json").read_text())
    for c in report["cases"]:
        if c["source"] == "learned_linear" and c["split"] == "evaluation" and c["seed"] == 19024 and c["pattern"] is None:
            jobs["validation"].append({"archive":str((collection/"traces.zip").relative_to(ROOT)),"family":c["family"],"seed":c["seed"],"trace":c["trace"],"sha256":c["sha256"]})
    report = json.loads((working/"report.json").read_text())
    for c in report["collection"]:
        if c["split"] == "train" and c["seed"] in (19010,19011):
            jobs["evaluation"].append({"archive":str((working/"trajectories.zip").relative_to(ROOT)),"family":c["family"],"seed":c["seed"],"trace":c["trace"],"sha256":c["sha256"]})
    report = json.loads((shift/"report.json").read_text())
    for c in report["cases"]:
        if c["family"] == "blocked" and c["source"] == "phase_memory-7" and 206200 <= c["seed"] <= 206207:
            split = "validation" if c["seed"] <= 206203 else "evaluation"
            jobs[split].append({"archive":str((shift/"traces.zip").relative_to(ROOT)),"family":"blocked","seed":c["seed"],"trace":c["trace"],"sha256":c["sha256"]})
    if len(jobs["validation"]) != 17 or len(jobs["evaluation"]) != 30: raise ValueError("fixed recording inventory differs")
    return jobs


def available_frames(episode):
    frames = episode["frames"]; omitted = int("observation" not in frames[-1])
    if omitted:
        if "action" in frames[-1]: raise ValueError("missing terminal observation accompanies a command")
        frames = frames[:-1]
    if any("observation" not in f for f in frames): raise ValueError("missing interior observation")
    return {**episode,"frames":frames},omitted


def consumed():
    bases = set(); traces = set()
    for name in PREVIOUS:
        r = json.loads((ROOT/"docs/phase-11"/name/"report.json").read_text())
        for dataset in r.get("datasets",{}).values(): bases.update(e["seed"] for e in dataset["episodes"])
        traces.update(c["header"]["source_sha256"] for c in r.get("recordings",[]))
    return bases,traces


def row_hash(observation,action,following):
    return sha(np.concatenate((observation,action,following)).astype("<f8").tobytes())


def coverage(data,meta):
    usable = (data["observation"][:,12] == 1)&(data["observation"][:,11] <= .2+1e-9)&(data["observation"][:,40:65].sum(axis=1) >= 5)
    seen = {}; rows = []; duplicates = []
    for e in meta:
        for i in range(e["start"],e["stop"]):
            if not usable[i]: continue
            key = (e["family"],row_hash(data["observation"][i],data["action"][i],data["next_observation"][i]))
            if key in seen: duplicates.append({"family":e["family"],"row":i,"previous_row":seen[key]})
            seen[key] = i
    for family in FAMILIES:
        selected = [e for e in meta if e["family"] == family]; ids = [e["id"] for e in selected]
        count = int((np.isin(data["recording_id"],ids)&usable).sum())
        minimum = 60 if family == "blocked" else 20
        passed = count == 0 if family == "range_dropout" else count >= minimum
        if family == "blocked": passed &= len({e["seed"] for e in selected}) >= 4
        rows.append({"family":family,"recordings":len(selected),"bases":sorted({e["seed"] for e in selected}),"usable_rows":count,
            "unique_usable_rows":sum(k[0] == family for k in seen),"minimum":0 if family == "range_dropout" else minimum,"supported":family != "range_dropout","passed":bool(passed)})
    return {"families":rows,"duplicates":duplicates,"passed":not duplicates and all(r["passed"] for r in rows)}


def execute():
    configure_cpu(7,threads=1); budget = Budget(90,updates=0,physical_queries=0,policy_queries=0,prediction_queries=0)
    jobs = metadata_jobs(); used_bases,used_traces = consumed()
    input_paths = {j["archive"] for v in jobs.values() for j in v}
    input_paths |= {"docs/phase-11/"+n+"/report.json" for n in PREVIOUS}
    paths = ["training/kessel_lab/"+n+".py" for n in ("sensor_recording_cohorts","sensor_records","observations","range_supervisor")]
    plan = begin(D,"docs/adr/0096-recording-coverage-and-height-comparison.md",paths,{"kind":"structural-recording-cohorts-v1","jobs":jobs,
        "inputs":{p:sha((ROOT/p).read_bytes()) for p in sorted(input_paths)},"consumed_bases":sorted(used_bases),"historical_not_globally_fresh":True,"field_recordings":False})
    r = {"plan":plan,"complete":False,"errors":[],"budget_stop":None,"datasets":{},"recordings":[],"coverage":{},"runtime_admitted":False}
    try:
        identities = set(); trace_ids = set(); split_bases = set()
        with zipfile.ZipFile(D/"recordings.zip","w",compression=zipfile.ZIP_STORED) as output:
            for split in ("validation","evaluation"):
                bases = {j["seed"] for j in jobs[split]}
                if bases&used_bases or bases&split_bases: raise ValueError("recording base overlap")
                split_bases |= bases; collected = []
                for job in jobs[split]:
                    budget.check()
                    with zipfile.ZipFile(ROOT/job["archive"]) as source: raw = source.read(job["trace"])
                    if sha(raw) != job["sha256"] or job["sha256"] in used_traces|trace_ids: raise ValueError("trace changed or overlaps consumed/cohort data")
                    trace_ids.add(job["sha256"]); original = json.loads(gzip.decompress(raw)); episode,missing = available_frames(original)
                    if episode["scenario"]["seed"] != job["seed"] or episode["scenario"]["family"] != job["family"]: raise ValueError("recording scenario differs from frozen metadata")
                    converted = from_episode(episode,archive=job["archive"],member=job["trace"],source_sha256=job["sha256"])
                    header,rows,stats = parse(converted)
                    if header["recording_id"] in identities: raise ValueError("recording identity overlap")
                    identities.add(header["recording_id"]); collected.append((header,rows))
                    name = split+"-"+header["recording_id"]+".jsonl.gz"; output.writestr(name,converted)
                    r["recordings"].append(dict(split=split,member=name,sha256=sha(converted),header=header,stats=stats,
                        omitted_missing_terminal_observations=missing,omitted_partial_terminal_snapshots=len(episode["frames"])-len(rows)))
                data,meta,skipped = pairs(collected); write_archive(D/f"{split}.npz",data)
                r["datasets"][split] = dict(rows=len(data["action"]),episodes=meta,skipped_intervals=skipped,logical_sha256=logical_hash(data,meta))
                r["coverage"][split] = coverage(data,meta)
                if not r["coverage"][split]["passed"]: raise ValueError("fixed recording cohort has insufficient or duplicated usable coverage")
                print("recording coverage",split,[(f["family"],f["usable_rows"]) for f in r["coverage"][split]["families"]],flush=True)
        budget.check()
        if sum(p.stat().st_size for p in D.rglob("*") if p.is_file()) > 32*1024**2: raise TimeoutError("artifact_cap")
        r["complete"] = True
    except TimeoutError as error: r["budget_stop"] = str(error)
    except Exception as error: r["errors"].append(type(error).__name__+": "+str(error))
    r["cost"] = budget.report(); seal(D,r); print("cohort audit",r["complete"],r["errors"],r["budget_stop"],r["cost"],flush=True)
    if not r["complete"] or r["errors"] or r["budget_stop"]: raise SystemExit(1)


if __name__ == "__main__": execute()
