# Temporal sensor repair

This follow-up improves local-height and load prediction while keeping the
previous motion predictor frozen. It still **fails complete qualification**.
Validation selects no model/threshold, so every live runtime remains unchanged.
All data is recorded synthetic evidence, as requested.

## What changed

A six-observation causal window supplies past range and load measurements.
Known sensor mount calibration places observed range samples in a common frame;
the frozen model's predicted proprioception places the next sampling grid.
Nearest fresh valid samples supply a conventional height prior. No physical
state, global pile, cell origin, density, simulator transition or future sample
enters prediction. This is calibrated local resampling, not learned perception.

The [consumed-data diagnosis](sensor-temporal-diagnosis-evidence/report.json)
shows that this geometry more than halves height MAE. A simple load trend
regresses loading/unloading transitions. Three small residual head pairs instead
learn load corrections and shared per-cell height corrections. Forty-five
recordings are reserved for fitting an empirical error-score network; the heads
bootstrap the other 177. Its score predicts error, not probability. Motion and
validity outputs/weights remain frozen and are checked against the old model.

All 222 previous recordings become explicitly consumed training development
data. New validation and evaluation use thirteen historical recordings each at
bases 19012 and 19013. They were unused by previous sensor studies, but are not
globally fresh physics or field data. Recording identities, bases, chronological
windows and fold assignments are disjoint and retained.

## Results on identical rows

These are **all 4,623 raw evaluation rows**, including forecasts with unavailable
current range. They are diagnostics, not admitted predictions: the frozen
selection is none. The earlier 7.88% result uses a different cohort and must not
be compared directly with this table.

| Method | Joint high errors | Height MAE, m | Load MAE, kg |
| --- | ---: | ---: | ---: |
| Previous frozen repair | 13.28% | 0.02088 | 7.92 |
| Frozen motion/load with temporal nearest height | 8.15% | **0.00574** | 7.92 |
| Temporal residual heads | **6.10%** | 0.01008 | **7.17** |
| Persistence | 63.08% | 0.01675 | 11.34 |

The new heads reduce joint high errors by 54.07% and height MAE by 51.72% relative
to the previous repair on those same rows. Speed MAE remains 0.00525 m/s because
its predictor is frozen. The geometry baseline already contains the old learned
motion/load model. Its lower height MAE is retained: the new height residual head
does not beat nearest geometry alone, even though joint errors improve.

## Remaining failures and coverage

All original error limits, >=50% usable-input coverage and the twenty-row family
minimum remain unchanged. Calibration now considers every family requirement
before selecting the highest coverage percentile. No percentile qualifies.

Validation has 5,989 rows and 2.94% raw high errors, but impaired-range error is
19.12% on its usable inputs. The blocked-path recording has only twelve usable
rows, below the twenty-row minimum even with zero observed errors. Report that
as insufficient coverage, separately from prediction failure.

The completed evaluation's **usable-input diagnostics** are:

| Family | Usable rows | High errors |
| --- | ---: | ---: |
| Ridge | 355 | 5.63% |
| Rubble | 386 | 11.66% |
| Steep | 208 | 5.29% |
| Range impaired | 437 | 21.28% |
| Blocked | 11 | 0%, insufficient coverage |
| Range dropout | 0 | Unsupported |

These are not newly admitted family results. No model was selected before the
evaluation recordings were opened. Impaired range, rubble and insufficient
blocked-path coverage keep qualification failed. No threshold or weights were
changed after evaluation. A further study needs a declared cohort with enough
blocked-path evidence and must preserve these failures.

## Missing recording tails and bounded work

The first [training/validation capsule](sensor-temporal-evidence/report.json)
completes all 5,500 updates and validation, then rejects evaluation because the
older recordings have state-only terminal display snapshots. The failed capsule
and its weights remain intact. Under ADR-0095 the
[separate completion](sensor-temporal-completion-evidence/report.json) loads the
same weights and byte-identical selection, omits thirteen missing-observation
terminal display frames and rejects any missing interior observation. It never
reconstructs sensors from state or makes an incomplete interval into a target.
Original source hashes and explicit omitted-tail counts remain available.

The diagnosis takes 8.32 seconds, the first training run 23.14 seconds and the
completion 3.01 seconds, each on one CPU thread. Training has a 240-second/5,500-
update cap; diagnosis/completion have separate 90-second caps. Retained capsules
stay within 16/64/32 MiB respectively. Completion performs zero updates; all
stages perform zero physical/policy queries. No browser or service starts.

## Verification

    python3 scripts/verify-sensor-temporal.py
    PYTHONPATH=training training/.venv/bin/python -m pytest training/tests_lab/test_sensor_temporal_geometry.py training/tests_lab/test_sensor_temporal_model.py -q

The standard-library verifier reconstructs every held-out sensor pair and causal
window, fold/source lineage, calibration, frozen selection, raw errors, component/
regime tables and failed gates, including the preserved packaging failure.
Numerical tests replay every held-out prediction with simulator access disabled,
recompute training-only height normalisation, check frozen motion weights and
reject future/gapped/privileged histories. Geometry tests cover calibrated
rotation/translation, unavailable range and recording-boundary handling.

The offline API is `sensor_temporal_model.load(checkpoint, base_checkpoint)` and
`model.predict(history, actions, present)`. History contains exactly the three
numeric sensor channels, newest-first across six slots; absent past slots are
masked. This checkpoint remains experimental. Runtime admission, control
assistance, field validation and visual acceptance remain separate.
