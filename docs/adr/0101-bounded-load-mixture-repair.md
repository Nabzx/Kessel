# ADR-0101: Fit a bounded load-only mixture and evaluate unused recordings

Status: Accepted within the maintainer's instruction to continue the load repair
and untouched evaluation. Earlier failed sensor receipts remain immutable.

## Load-only change

The last final impaired-range cohort has nine load, two speed and one height
high errors. It is consumed diagnosis, never a new untouched evaluation. Fit
one fixed learned mixture of four causal load proposals: the frozen selected
sensor forecast, current measured load, mean of the available six contiguous
loads, and the existing six-sample least-squares load trend. Each proposal is
bounded to 0..3500 kg. Known filtering/trend calculations stay explicitly
conventional; only their mixing weights are learned.

Use the existing 171 temporal load features. Each of three gates has dimensions
171 -> 32 -> 32 -> 4 with SiLU hidden activations and softmax mixture weights.
Seeds are 607/709/811; initialise the final logits to zero. Average the three
convex mixtures. Change only output load. Keep every old checkpoint weight,
position, heading, joints, speed blend, geometric height, validity, freshness,
input-usability rule and empirical score unchanged. The original score does
not become a probability or a fitted error estimate for the new load head.
Recalibrate its scalar threshold empirically on validation only.

Training uses ADR-0094's 222 already consumed recordings only. Keep recording
indices divisible by five out of gate fitting, report their training-partition
diagnostics, and bootstrap the other 177 episodes per member. Adam 0.001,
batch 256, exactly 750 updates per member, clipped gradient norm 1, and MSE of
next observed load divided by the fixed 50 kg error scale. Do not denoise labels,
use privileged state, import physical targets, select a seed or fit on either
ADR-0098 split. Use one CPU thread, at most 180 seconds, 2250 updates, zero
physical/policy queries and 32 MiB. Pin code, data and checkpoints before fitting.

## Calibration and fresh evaluation

Reuse ADR-0098's prospective thirteen-recording split for validation. It is
explicitly consumed calibration, not new evidence. Retain all six score
percentile trades (10/25/50/75/90/100); select greatest accepted coverage among
trades passing every original family/benefit/error/coverage gate. No candidate
architecture or optimiser setting is selected on this data. Freeze weights,
threshold and selection receipt before any new physical rollout. Keep the last
final split diagnostic-only and do not run new forecasts on it in this study.

The next final cohort uses the original reserved bases 207428..207431, taking
the first initially feasible base per standard family. All thirteen selected
identities must be unused by every earlier retained rollout. Screen and compare
exact state/pile fingerprints and certificates against the original reservation.
Re-audit all available newer Git/current raw and nested container evidence before
policy/transition queries; immutable original-inventory reuse is allowed only
for identical raw hashes. Recognise prior zero-query reservation/screening
declarations by exact pinned hash and verified zero-query provenance, never
ignore an experimental rollout or accept another blob by its filename. Preserve
audit errors/hits and all outcomes. Do not replace a selected case based on its
result. No physical replay. Acquisition has a hard parent deadline of 180 seconds,
one CPU thread, at most thirteen recordings, 8000 physical/planner decisions
and 32 MiB. This is a new bounded follow-up, separate from the completed
ADR-0098 allowance. Preserve partial/stopped receipts and do not retry physics
under a reset budget.

Convert only actual recorded sensors with the strict existing importer, retain
partial-terminal omissions and hashes, and require >=60 unique usable blocked
pairs, >=20 per other usable family, zero usable range-dropout pairs, and no
within-family usable pair duplicates or seed overlap with calibration/training.
Score once under the frozen threshold in a separate one-thread, 180-second,
zero-physics stage with a 32 MiB cap. Keep all original gates unchanged: >=100
accepted pairs, >=50% usable-input coverage, <=10% joint high errors, >=10%
speed or height benefit over persistence on identical accepted pairs, and
>=20 accepted pairs with <=10% high errors in every usable family. Also report
the frozen model's load/joint errors on the same pairs. Never retune on final
results, pool validation into final, or remove a failing family to claim a pass.

Passing recorded evidence is conditional on the frozen current controller,
no injected patterns and the initial feasible synthetic envelope. Missing range,
other controllers, prepared fixtures and field equipment remain unsupported.
Runtime admission requires a separate frozen integration/equivalence protocol.
No browser, service, visual acceptance, release or publication changes here.
