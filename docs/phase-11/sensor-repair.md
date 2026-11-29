# Causal sensor forecast repair

The later [temporal sensor repair](sensor-temporal-repair.md) uses these consumed
recordings as development data and improves local geometry/load prediction on
another disjoint historical cohort. Its full qualification still fails. This
earlier study and its original failed selection remain intact.

The sensor-only repair improves prediction on disjoint historical recordings,
but **does not pass complete family qualification**. Its frozen validation
selection is neither model nor prior, so no runtime predictor is replaced and
no control assistance is enabled. Original failed weights and studies remain
intact. This work uses recorded synthetic traces as requested.

## What failed and what changed

The [consumed-data diagnosis](sensor-diagnosis-evidence/report.json) separates
movement, loading, unloading, stationary and missing-range errors. On 32,140
previous evaluation rows, the old MLP exceeds the speed limit 4,295 times, the
load limit 2,442 times and the height limit 1,809 times; components can overlap.
Height and speed MAE are worse than persistence. A conventional causal prior
reduces joint high errors from 24.51% to 10.22% without training.

The new predictor learns residual corrections over that explicit prior: integrate
position from observed speed/heading, extrapolate speed/load from the previous
available sample, persist local height and advance the scheduled clock. The prior
is conventional. Three small networks learn corrections from numeric observations
and action history only. They do not receive physical state, friction, density,
global pile, phase, family, future observations or simulator transitions.

All 196 previously consumed recordings become training development data, including
the old validation/evaluation splits. This is disclosed reuse, not a new fresh
result on those old rows. Validation uses thirteen historical working-policy
episodes at base 19022; evaluation uses thirteen at 19023. These were unused by
the previous sensor study but already existed as physical recordings. They are
not globally fresh random samples or field data. Complete identity/base split
lineage, source hashes and strict packet conversion are retained.

## Common-row evaluation

All four methods below use the same **3,046 accepted rows** from the 3,207-row
evaluation set. The repaired model's validation-frozen threshold accepts 100% of
currently usable inputs. Missing usable range remains unsupported. This table
does not compare the old study's 21.97% figure on a different cohort.

| Method | Joint high errors | Speed MAE, m/s | Valid-height MAE, m | Load MAE, kg |
| --- | ---: | ---: | ---: | ---: |
| Old frozen sensor MLP | 11.49% | 0.01953 | 0.01300 | 12.37 |
| Persistence | 74.95% | 0.02496 | 0.00776 | 15.80 |
| Conventional causal prior | 10.01% | 0.00762 | 0.00776 | 5.64 |
| Repaired residual ensemble | **7.88%** | **0.00376** | 0.01199 | 6.55 |

The repaired ensemble reduces common-row high errors by 31.43% relative to the old
MLP, and speed MAE by 80.77%. Relative to the prior alone, joint high errors fall
by 21.31% and speed MAE by 50.73%. Local-height MAE is still worse than persistence;
the remaining problem is not solved by stronger motion prediction.

## Why qualification remains failed

The original error limits remain position 0.05 m, speed 0.05 m/s, load 50 kg and
mean target-valid height 0.05 m. This follow-up also requires >=50% usable-input
coverage and every family with usable inputs to have >=20 accepted rows with
<=10% high errors. It keeps a separate >=5% improvement over the conventional
prior requirement for a learned-value claim.

The aggregate error and speed-benefit checks pass on both new splits, and learned
corrections beat the prior. However, validation fails ridge, rubble, steep and
range-impaired family checks. Consequently **neither model was selected before
evaluation observations were opened**. Evaluation is retained as a diagnostic:

| Failed evaluation family | Accepted rows | Joint high errors |
| --- | ---: | ---: |
| Range impaired | 186 | 53.23% |
| Rubble | 265 | 15.85% |
| Steep | 222 | 11.71% |

Range dropout has zero accepted rows and remains unsupported. The
[post-study diagnosis](sensor-repair-analysis-evidence/report.json) localises
the residual failure: height dominates rubble/steep errors, while range-impaired
recordings have both load and height violations. None of the six predeclared
validation uncertainty percentiles satisfies all family requirements. A lower
cutoff therefore cannot be presented as a complete repair. No weights, threshold,
selection, target or error limit was changed after evaluation.

The study uses 4,500 optimiser updates, one CPU thread and 10.76 seconds within
its 240-second/64-MiB cap, with zero physics or policy queries. The initial
preflight corrected a source-container filename before capsule creation or
numerical work. Diagnosis and post-study analysis each use zero updates/physical
queries and take less than one second, within separate 60-second caps.

## Review and reproduce

- [Protocol](../adr/0092-causal-sensor-residual-repair.md).
- [Complete report and frozen selection](sensor-repair-evidence/report.json).
- Saved weights: `sensor-repair-evidence/sensor.pt` and its SHA-256 sidecar.
- Raw datasets, four-method predictions, source capsule and converted packets
  accompany the report. Every omitted partial terminal snapshot remains in its
  original hashed source archive.

    python3 scripts/verify-sensor-repair.py
    PYTHONPATH=training training/.venv/bin/python -m pytest training/tests_lab/test_sensor_repair.py -q

The standard-library verifier reconstructs training concatenation, every held-out
causal pair, training-only residual scales, validation calibration/selection,
common-row comparisons, family failures and component/regime diagnosis. Tests
replay saved predictions with simulator transition/state access disabled and
reject missing, future, gapped or privileged history inputs.

`kessel_lab.sensor_repair_model.load()` exposes the frozen offline predictor
through the observation/action API. This is an evaluated research checkpoint,
not a qualified replacement for the live inspector. A further repair should
address moving local geometry and noisy/missing measurements, with a new protocol
and another unused recording cohort. Do not simply rerun this evaluation until
it passes. No browser, service, deployment or human visual acceptance is involved.
