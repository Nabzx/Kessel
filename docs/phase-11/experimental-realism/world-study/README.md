# Matched multi-step world-model diagnostic

ADR-0114 corrects inspection of 396 empty-range target rows. Their raw zero
height placeholders are unavailable measurements, not zero error. Use the
source-linked `../corrected-received-errors.json` view. Training, calibration,
all load/position results and the failed gate are unchanged; raw files stay intact.

Refs #540–#543. Plan and sources were committed at 8bc6414 before this single
bounded run. Six 32-unit observed recurrent residual models compare one-step
and three-step objectives, with matched initialisation seeds 7/19/43, sixteen
updates each, eight windows per update and identical full rollout forward cost.
One-step training discards later losses; it does not gain extra data or updates.
All members, curves, calibration, received errors and interval diagnostics remain.

Existing off-arm recordings provide twelve training, one validation and seven
test trajectories. The forecast-on duplicates are excluded. Whole seed groups
207419, 207422 and 19020 remain disjoint. These are all consumed recordings;
the test is diagnostic reuse, not new untouched qualification or evidence of
domain generalisation. Validation has only the low-pile family. Test contexts
include conventional versus learned-actuator control, prepared stopping and
recovery/carry-loss/clearance faults, mostly in the nominal family. Missing
family coverage is not inferred from the repeated frame count.

Inputs contain past observed numeric channels, applied commands and the current
proposed command. The model has known physical scale/residual, unit-heading,
elapsed-clock and bound priors. It is an observed numeric hybrid, not learned
contact mechanics, perception or a replacement simulator. The model emits no
privileged phase, future observation or physical-state feature. Physical states
only supply post-hoc event labels in this diagnostic.

| Consumed test load MAE (kg) | One step | Multi step |
| --- | ---: | ---: |
| Teacher-forced horizon 1 | 12.2202 | 12.1725 |
| Teacher-forced horizon 3 | 12.6591 | 12.6048 |
| Free-rollout horizon 3 | 37.2188 | 37.0355 |

This small change is descriptive on reused data, not a statistically demonstrated
control benefit or sample-efficiency claim. Teacher-forced and open-loop errors
stay separate at horizons 1/2/3. Range validity and freshness Brier scores, masked
height errors, load-change, stopping, slip and missing-range subsets remain in
the report, including empty event denominators. Load-change events can include
release/spillage, not only bucket extraction.

Ensemble load disagreement is empirical, not a calibrated probability. Gaussian
mixture-moment intervals retain observed coverage and width by test family;
nominal horizon-one load coverage is about 96.4%, with about 211.6 kg mean width.
This does not qualify those intervals. The validation-only rule requires at
least 50% coverage and at most 10% high-error predictions. **No threshold passes**,
so the threshold is null and every test prediction is refused. Zero accepted
errors here means zero accepted predictions, not perfect accuracy. The threshold
file is retained before test evaluation and remains unchanged afterwards.

The worker charges 96 optimiser operations and 43,104 neural sequence rows,
zero physical decisions and zero teacher queries. Worker time is about 2.12 s;
the parent reports about 6.36 s including imports/data/process overhead, within
the 120 s worker and 135 s parent caps. Six final checkpoints and the latest
progress checkpoint are retained. No training seed was dropped or replaced.

`scripts/verify-experimental-world-study.py` checks current source hashes,
partition separation, every saved member, cost caps, calibration identity,
acceptance arithmetic and parent completion without importing a model.

The worker's original `files.json` hashed its still-open log before final stdout
was flushed. It is retained as emitted. `receipt-files.json`, made after the
parent closed the process, is the authoritative outer manifest over all closed
files, including that original manifest and final log/status. No model, score,
threshold, source or consumed-data result was changed to correct this packaging
timing defect. This adds no new run or admission. Human visuals, field validation
and useful learned control remain separate.
