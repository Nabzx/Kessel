# ADR-0094: Temporal height and load residual repair

Status: Accepted for the continued sensor repair. Extends ADR-0093 with one
fixed learned repair. Preserves every earlier failed gate and live runtime.

## Fixed design and data

Temporal nearest-sample geometry cuts consumed evaluation height MAE from
0.01279 m to 0.00529 m; an unweighted load trend regresses transition errors.
Keep the ADR-0092 proprioception predictor frozen. Replace only its load and
local-height outputs with three small residual head pairs. Heights start at the
nearest valid temporal sample using ADR-0093's calibrated positions. Load starts
at the frozen model prediction; observed history supplies filtering context.
Never use the simulator's cell grid, origins, physical state, density or targets
as inference inputs. Known mount calibration stays explicitly conventional.

Training uses all 222 consumed recordings from `sensor-repair-evidence/`, now
including its former validation/evaluation. Use six chronological observations
and historical actions, with window identity/time checks and zero padding.
New validation/evaluation are the thirteen cases each at bases 19012/19013 in
`working-policy-refit-evidence/trajectories.zip`, selected by metadata and hashed
before sensor access. They were unused by retained sensor studies. They are
historical synthetic recordings, not globally fresh physics or field evidence.
Reject base/recording/trace overlap and preserve raw targets/packet lineage.

The load head is 171 -> 64 -> 64 -> 1, using the old 139 causal features plus
six past loads, load differences, presence, speeds and valid-range fractions,
the frozen next-load proposal and conventional six-sample load trend. The shared
height head is 26 -> 32 -> 32 -> 1 for each of 25 cells: three neighbour heights,
distances, ages and validity; current height/mask and frozen predicted height;
cell coordinates, speed/joint/action context, contrast and predicted point motion.
Both heads initialise to zero correction. Use training-only residual scales.

Reserve recording indices divisible by five for confidence fitting. Fit each
residual member on bootstrapped remaining episodes, seeds 101/211/307, Adam
0.001, batch 128, exactly 1500 updates/member. Load loss is normalised MSE;
height MSE uses only target-valid cells. Predict nonnegative heights and rated
load bounds; do not denoise targets or alter old motion/validity predictions.

After freezing heads, fit a 176 -> 64 -> 64 -> 4 softplus confidence network on
the reserved recordings only: 171 load inputs plus nearest-distance mean/p95,
contrast, missing-range fraction and observed load standard deviation. Fit
normalised absolute position/speed/load/height errors with smooth-L1, Adam
0.001, batch 256, 1000 updates. This is an empirical error score, not calibrated
probability. Selection score is its maximum component plus RMS normalised
load/height ensemble spread. Target-derived errors never enter inference.

## Qualification, comparison and caps

Keep all original error limits, >=100 accepted rows and >=50% usable-input
coverage, >=10% speed/height benefit over persistence, and >=20 accepted rows
with <=10% high errors in each family with usable input. Range dropout remains
unsupported with zero coverage. Choose the highest validation coverage among
10/25/50/75/90/100 score percentiles satisfying *all* these family requirements;
the previous aggregate-only ranking could retain a known failing family.
Freeze threshold and model selection before opening evaluation observations.

Compare against the frozen previous repair, persistence and frozen-motion/load
plus nearest-temporal-height baseline on identical accepted rows. The geometry
baseline already contains the old learned proprioception predictor; identify it
honestly. A separate added-learned-value flag needs >=5% lower joint high errors
than that baseline on common rows. Keep raw, component, regime and family errors,
confidence split lineage, complete windows, sources, weights and loss histories.
No selection or refit driven by evaluation results. Failed gates remain failed.

One CPU thread, 240 seconds, 5500 total updates, zero physical/policy queries and
64 MiB retained artifacts. Source snapshots precede work. Verify saved-weight
replay, strict causal input/history checks, split/fold disjointness and independent
error/selection reconstruction. A recorded passing gate does not admit a runtime
or demonstrate field perception, control benefit or RL. No browser/service starts.
