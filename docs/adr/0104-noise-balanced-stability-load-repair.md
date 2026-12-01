# ADR-0104: Fit one noise-balanced causal stability gate

Status: Accepted within the request to complete the audited repair and untouched
evaluation. Follows ADRs 0102–0103; preserves all earlier failed receipts.

## Fixed repair from the audit

Noisy observations are 6.62% of the original training pairs. History averaging
helps steady noisy loads but lags during changing loads. Fit one new load-only
mixture of the same four proposals as ADR-0101: the frozen selected forecast,
current measured load, available six-sample mean and causal least-squares trend.
All other outputs, old model weights, speed blend, geometric heights, usability
and original empirical score remain frozen. No family or noise metadata enters
inference. The score remains an old empirical ranking, recalibrated on validation.

Append eight observed-history stability summaries to the 171 old load features:
load standard deviation /50; detrended RMS residual /20; last contiguous load
increment /50; least-squares slope per 0.1-second decision /50; fractions of
contiguous increments >5 kg and <-5 kg; sample count /6; current-minus-mean /50.
Use only the six current/past observations, actions and presence flags. With one
sample, increment/slope/residual/fractions are zero. Do not use future or physical
load, diagnostic phase, seed, family, sensor-noise scale or target-validity as
an inference feature.

Three softmax gates have dimensions 179 -> 64 -> 32 -> 4, SiLU hidden activations,
zero initial output logits and seeds 907/1009/1103. Average their convex mixtures
and bound load to 0..3500 kg. No architecture, hyperparameter or training seed
search is allowed. Training uses the same 222 consumed recordings and original
next received load targets. Fit only the 177 episodes whose indices are not
divisible by five; keep 45 as diagnostic fold. Use recorded scene noise metadata
only to stratify the training sampler: half of each 256-pair batch from noisy
episodes and half from noiseless episodes, with separate episode bootstrap pools
per stratum and member. Read only `noise_scale` and `recording_id` from the
training diagnostic archive to verify this alignment. Never read physical-load
or diagnostic phase labels for fitting, denoise targets or use consumed final
observations as training data.

Adam 0.001, 750 updates/member, exactly 2250 total, gradient norm cap 1, MSE of
observed load divided by 50 kg. One CPU thread, 180 seconds, zero physics/policy
queries and 32 MiB. Retain sampler pools, row counts, losses, safe strata,
weights, original data hashes and fitted/reserved diagnostics. Pin source before
fitting. The old prospective thirteen-recording split is reused calibration;
retain six percentile trades and choose greatest coverage passing every original
gate. Freeze checkpoint and threshold before new acquisition. Keep old final
cohorts diagnostic-only and never run this repair on them as new evaluation.

## Unused final cohort and unchanged gates

The new pool is 207419, 207421, 207422, 207423, 207424, 207426, taking the first
initially feasible base per standard family. These globally unused bases remain
in the original verified reservation. Check exact initial fingerprints and
certificate; reject overlap with original harvest, ADR-0098 and ADR-0101 actual
rollouts and all training/calibration seeds. Re-audit available Git/current raw
and nested containers before queries, traversing every ZIP. Initial-state-only
declaration exceptions require exact hash and verified provenance. Keep every
selected outcome, including failures; no outcome-based replacement or physical
replay. A hard parent cap is 180 seconds, one CPU thread, thirteen recordings,
8000 physical/planner decisions and 32 MiB. Preserve partial/stopped evidence;
do not restart physics under a reset allowance.

Strictly convert actual recorded sensors and retain omissions, source hashes,
causal windows and unique within-family pairs. Require >=60 usable blocked pairs,
>=20 per other usable family and zero usable missing-range pairs. In a separate
one-thread 180-second, zero-update/physics/policy, 32 MiB scoring stage, apply the
frozen threshold once. All existing gates remain: >=100 accepted pairs, >=50%
usable coverage, <=10% joint high errors, >=10% speed/height benefit over
persistence on identical accepted pairs, and >=20 accepted pairs with <=10%
high errors in every usable family. Compare the original frozen model on those
same pairs and report added learned value separately. No final-driven retuning,
family removal or calibration/final pooling.

Support remains conditional on the frozen current controller, no injected pattern
and the initial feasible synthetic envelope. A recorded pass does not admit a
runtime: integration/equivalence needs a separate frozen protocol. Field equipment,
other controllers, prepared fixtures, browser/services, publication and human
visual acceptance remain outside this work.
