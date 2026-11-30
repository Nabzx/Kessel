# Fresh synthetic sensor recordings

The authorised acquisition and frozen evaluation are complete. The prospective
check passes; the final check **fails impaired range**. No sensor model is
admitted to a live runtime.

## Acquisition and scope

The [acquisition receipt](sensor-fresh-recording-evidence/report.json) retains
26 new physical rollouts, thirteen standard families in each fixed split.
Initial states were previously screened but never rolled out. The original
reservation plus an incremental raw/container audit checks available retained
Git and local evidence before any controller or transition query. Reused audit
entries require identical raw SHA-256 hashes. It cannot cover unretained work.

Every rollout uses the frozen learned linear actuator with its conventional
progress, clearance and stopping supervisor, no injected pattern, and the
existing privileged initial feasibility certificate. The certificate only
selects the synthetic envelope; it is never a controller or predictor input.
These results do not qualify another controller, the full random generator,
missing range, prepared fixtures or field equipment.

The first attempt stopped on tuple/list metadata comparison. The second stopped
on a historical zero-query reservation declaration. Both retain their original
source snapshots and failed receipts. The corrections compare canonical JSON
and recognise exact, verified declaration hashes. They change no cohort,
controller, model or gate. All attempts combined used **111.14 seconds**, one
CPU thread and **6,516 physical decisions**, within 180 seconds and 16,000.
There are 6,011 actual learned actuator calls and no physical replays or training.
All 26 recorded task/stop checks pass. Acquisition artefacts total 3.62 MiB.

## Frozen predictor results

The [evaluation receipt](sensor-fresh-qualification-evidence/report.json) keeps
the old checkpoint weights, geometric heights, 50% speed blend and threshold
`0.4660301626559279`, selected before acquisition. No calibration or selection
uses either new split. Scoring takes 3.97 seconds with zero physical, policy or
training queries. Every target is a subsequently received sensor observation,
never reconstructed from the privileged physical state.

| Check | Causal pairs | Accepted pairs | Usable coverage | High errors | Gate |
| --- | ---: | ---: | ---: | ---: | --- |
| Prospective | 3,282 | 2,676 | 86.49% | 2.80% | Pass |
| Final | 3,214 | 2,782 | 91.30% | 2.80% | Fail |

The aggregate and benefit checks pass in both splits. On the same final accepted
pairs, speed MAE is 0.00438 m/s against persistence's 0.02140 m/s; height MAE is
0.00315 m against 0.00554 m. These averages do not replace the family gate.

| Family | Prospective accepted/high errors | Final accepted/high errors |
| --- | ---: | ---: |
| Blocked | 109 / 2.75% | 108 / 1.85% |
| Rubble | 276 / 8.33% | 268 / 7.09% |
| Impaired range | 92 / 7.61% | **114 / 10.53%** |

The final impaired-range family has **12 high-error predictions among 114
accepted**, exceeding the unchanged 10% limit. Nine exceed the 50 kg load-error
limit, two exceed the 0.05 m/s speed limit and one exceeds the 0.05 m height
limit. These component counts concern this fixed final cohort, which is now
consumed for diagnosis. They do not authorise tuning on it and reporting it as
untouched again. Every other usable final family passes. Range dropout has zero
usable rows and remains unsupported.

The blocked coverage requirement is met by 109/108 unique usable pairs. Strict
conversion retains source hashes and explicitly omits partial terminal intervals.
No duplicate usable pair within a family or across splits inflates coverage.

Both historical held-out failures remain failed. Fresh current-controller
results have a narrower scope and do not supersede them. The next model work
would target load prediction on training data, freeze the repair and evaluate
another untouched cohort under the same gates. This acquisition allowance is
complete; no further recordings were generated.

## Verification

    python3 scripts/verify-sensor-fresh.py
    PYTHONPATH=training training/.venv/bin/python -m unittest discover -s training/tests_lab -p 'test_sensor_fresh*.py' -v

Independent checks reconstruct source packets, causal pairs, history windows,
material ledgers, resource totals, fixed selection and unchanged error gates.
Numerical tests replay every saved forecast and all 6,516 commands/supervisor
decisions with physical stepping and privileged state access disabled. That
command replay is separate from physical replay and adds no simulation steps.
Cross-platform replay permits float roundoff at `1e-12`; supervisor modes,
override flags, keys, sequence lengths and other discrete values compare exactly.
The original command bytes and source hashes remain immutable.

Existing runtimes and walkthrough visuals are unchanged. No browser or service
was started. Human visual review tickets #351/#385 remain open.
