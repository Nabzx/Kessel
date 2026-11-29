# ADR-0092: Causal sensor residual repair on recorded holdouts

Status: Accepted for the 29 November sensor repair. Extends ADR-0091 with one
fixed repair and recording-only qualification. Does not change old models,
their source, failed gates, live wrappers or control assistance.

## Diagnosis and split

The consumed MLP has 4,295 speed, 2,442 load and 1,809 height limit violations
on 32,140 old evaluation rows. Persistence has lower speed and height MAE.
Causal finite-difference speed/load extrapolation with a kinematic position prior
reduces the joint high-error fraction from 24.51% to 10.22%. These are consumed
diagnostics, not new qualification.

Use all 196 previous sensor recordings as training development data: former
training, validation and evaluation are now explicitly consumed training. Preserve
their hashes and concatenate their verified causal arrays/episode identities.
The fixed new validation and evaluation recordings are the thirteen working-policy
episodes each at bases 19022 and 19023 in `structured-dynamics-evidence/`.
The source container is `trajectories.zip`. A preflight filename lookup failed
before source-capsule creation, training or held-out sensor access; the correction
changes no cohort, observation, model setting or gate.
Select them from report metadata and pin all trace hashes before reading sensor
values. These complete historical recordings were not used by the previous sensor
study. They are not globally fresh physics, new random generator samples or field
data. Reject base, recording ID and exact trace overlap with training or each
other. Convert via the unchanged strict packet converter, retaining original
hashes, omitted terminal counts, causal gaps and full split lineage.

## One frozen repair

Keep the observation/action API and its 139 causal features. The explicit prior
copies local height, extrapolates speed/load from one available previous sample,
advances position using observed heading/speed and advances the decision clock
by 0.1 s. Missing history gives no finite-difference extrapolation. Use observed
data only; no simulator state, physical parameters, phase, family or future
observation enters prediction. State known bounds, unit-heading and scheduled
clock priors explicitly. The prior is conventional, not a learned model.

Fit three seeded 128/128-unit residual MLPs to corrections against that prior,
using training-only residual scales. Keep architecture/seeds/optimiser, batch 256
and learning rate 0.001 from ADR-0088, with exactly 1500 updates/member (4500 total).
Height loss uses only target-valid cells; stochastic validity/freshness remain
probability outputs. Save complete member histories, bootstrap episode draws,
weights and prediction arrays. No sweep, early stopping or final-driven refit.

Compare raw learned corrections, the prior alone, persistence and the frozen
old MLP on common rows. Keep raw error components and per-regime/per-family
results, even if the corrected model loses. The old MLP receives the same causal
recorded observations and histories, never refitted weights.

## Frozen qualification and selection

Use the original high-error limits: position >0.05 m, speed >0.05 m/s, carried
load >50 kg or mean target-valid height >0.05 m. Retain stochastic validity and
freshness Brier errors separately. Require current fresh range with >=5 valid
cells for forecast use; report zero range-dropout coverage rather than guessing.

For the repaired model choose the highest validation coverage uncertainty
percentile from 10/25/50/75/90/100 with >=100 accepted rows and <=10% joint high
errors. Add a minimum 50% coverage of usable inputs, so qualification cannot be
achieved by accepting a tiny easy subset. Keep the validation threshold unchanged
on evaluation. Report the conventional prior on the same accepted rows, plus its
ungated usable coverage; do not disguise prior performance as neural benefit.

Final qualification needs finite/bounded outputs, >=100 accepted rows, >=50%
usable-input coverage, <=10% joint high errors and >=10% improvement over
persistence in speed or height MAE on those same rows. Every primary family with
usable inputs needs >=20 accepted rows and <=10% high errors; range dropout must
remain explicitly unsupported. A separate learned-value flag requires >=5% lower
joint high-error fraction than the prior on exactly the same accepted rows. Never
claim learned value merely from a passing hybrid gate.

The prior has no learned uncertainty; its alternative qualification uses every
usable input and the same final error/benefit/family gates. Select the repaired
model if its validation gates and learned-value flag pass, otherwise the prior
if its validation gates pass, otherwise neither. Freeze this selection before
opening evaluation observations. Preserve a failed final result without changing
selection or thresholds. No runtime admission follows from recorded qualification.

One CPU thread, 240 seconds, 4500 optimiser updates, zero physical/policy queries,
64 MiB retained evidence. Keep all failures and stop on caps. Source snapshots
precede numerical work; prediction replay, independent lineage/error verification
and leakage tests precede merge. No browser, service or public deployment.
