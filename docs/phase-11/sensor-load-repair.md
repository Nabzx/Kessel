# Load-only mixture repair

The bounded repair and untouched recorded evaluation are complete. The final
gate **still fails impaired range**. The model remains experimental and gains
no live admission.

## Fixed repair and training boundary

Three small learned softmax gates blend four load proposals: the frozen selected
forecast, current sensor load, the mean of up to six contiguous loads, and the
existing least-squares load trend. The mean and trend are conventional priors.
Only mixing weights are trained. All other outputs, neural checkpoints, the
50% speed blend, geometric heights, input-usability rules and the empirical
score remain unchanged. The score is recalibrated on reused validation; it is
not a probability or a newly fitted error estimate for this load head.

The [training receipt](sensor-load-repair-evidence/report.json) uses the original
222 consumed recordings, comprising 49,039 sensor pairs. Fitting bootstraps
177 episodes; 45 remain a training-partition diagnostic fold. Neither the
previous prospective nor final cohort supplies training labels. Adam performs
exactly 750 updates per member, 2,250 total, on one CPU thread in 11.26 seconds
within 180 seconds. No new physics or policy queries occur.

| Training partition | Pairs | Frozen load MAE, kg | Mixture load MAE, kg |
| --- | ---: | ---: | ---: |
| Fitted | 39,732 | 4.6930 | 4.6574 |
| Reserved diagnostic fold | 9,307 | 4.3165 | 4.2796 |

The old prospective thirteen-recording split is explicitly reused calibration.
The fixed mixture passes its validation gate. The unchanged selection rule
chooses the passing 90th score percentile, threshold `0.508733245991731`.
Weights, source hashes and this threshold are frozen before acquisition.
No model query in this study revisits the previous failed final sensor cohort.

## Untouched acquisition and outcome

The [new recording receipt](sensor-load-recording-evidence/report.json) contains
thirteen unused rollouts under the same current controller, no injected pattern
and the existing initial feasible envelope. Bases 207428..207431 are screened
against the original reserved state/pile hashes and certificate; the first
feasible base is fixed per family. Prior physical rollouts do not use these
bases. Exact raw/container history and current-file audits precede execution.
Every ZIP is traversed so old container inventory entries cannot hide gzip
JSONL members introduced after that audit. Initial-state-only declarations are
allowed only by exact hash with verified provenance. All outcomes are retained.

All thirteen task/stop checks pass. Acquisition uses one CPU thread, **3,167
physical decisions and 60.61 seconds**, below the 8,000-decision / 180-second
follow-up cap. There are 2,943 learned actuator calls, no physical replays and
2.20 MiB of acquisition artefacts. This is separate from the completed earlier
26-recording allowance.

The [final evaluation](sensor-load-evaluation-evidence/report.json) applies the
frozen model and threshold once to 3,157 causal pairs. It accepts 2,805 pairs,
93.78% of usable input. Scoring takes 2.34 seconds with zero training, physical
or policy queries. Strict conversion retains packet hashes and actual observed
targets, omits partial terminal intervals, and never reconstructs sensors from
physical state. Blocked coverage has 108 unique usable/accepted pairs.

| Final result on identical accepted pairs | Mixture | Frozen model |
| --- | ---: | ---: |
| Load MAE, kg | 4.1153 | 4.1583 |
| Joint high-error fraction | 3.32% | 3.32% |

Aggregate coverage, bounds, persistence benefit and every usable family except
impaired range pass. That family has **15 high-error predictions among 122
accepted, 12.30%**, exceeding the unchanged 10% limit. Ten exceed the 50 kg load
limit, four the 0.05 m/s speed limit and two the 0.05 m height limit; component
counts overlap. Missing range has no usable pairs and remains unsupported.
The added-learned-value flag is false: the slight MAE improvement does not
demonstrate a joint-error benefit against the frozen model on these pairs.

These are different cases from earlier final cohorts. Their percentages are
not a paired improvement/regression comparison. Every old failure remains failed.
This final cohort is now consumed for diagnosis. Do not retune its threshold,
remove impaired range, pool calibration into final or present a repeat as new
qualification. Any subsequent repair needs another untouched evaluation.

## Verification and remaining boundary

    python3 scripts/verify-sensor-load.py
    PYTHONPATH=training training/.venv/bin/python -m unittest discover -s training/tests_lab -p 'test_sensor_load*.py' -v

Independent checks reconstruct training/fold lineage, causal proposals and
windows, mixture arithmetic, unchanged outputs/scores, all calibration trades,
fresh seed/source/packet/pair provenance, unique coverage, material ledgers,
resource totals and the unchanged final gate. Saved-weight replay covers all
training, calibration and final predictions without physical/state access.
All 3,167 recorded commands and supervisor decisions replay without stepping
physics, with tight float-roundoff tolerance and exact discrete decisions.

No runtime is integrated from this failed receipt. The current-controller
synthetic scope does not qualify another controller, the full generator,
prepared fixtures or field equipment. Browser tabs, services, publication and
walkthrough visuals are untouched. Visual reviews #351/#385 remain open.
