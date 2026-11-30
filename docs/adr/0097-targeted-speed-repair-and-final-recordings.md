# ADR-0097: Target impaired-range speed and freeze a new recorded evaluation

Status: Accepted within the request to complete stages 1–4. ADR-0096's failed
held-out result remains immutable. Its blocked/rubble checks pass; impaired range
fails, driven primarily by speed errors. Do not retune it on that evaluation.

## One affected component

Keep selected geometric heights, learned load, all neural weights, position,
heading, joints, validity predictions and empirical score fixed. Change speed
only. Compare two predetermined variants: equal blending of the learned speed
and causal observed-speed extrapolation, and pure causal extrapolation. The
causal speed is current observed speed plus its difference from the previous
contiguous observation, clipped only to the rated -1.5..2 m/s range. Without
history it is current speed. This is an explicit conventional temporal prior,
not a newly trained motion model. Perform zero optimiser/physical/policy queries.

Use ADR-0096's validation cohort for calibration only. This is a reused validation
set, not fresh evidence. For each variant retain all six score percentile trades
and unchanged family/coverage/error/benefit gates. Choose greatest accepted
coverage, then lower joint high errors, then the 50% blend for a tie. Persist
variant, threshold, source and checkpoint hashes before final predictions.
The old empirical score is calibrated empirically on validation; do not call it
probability or claim its original error head describes the modified speed.

## New final recordings

Freeze all thirteen families at base 19014 in
`damped-reference-evidence/traces.zip`, plus the `phase_memory-7`, kind `blocked`
recordings at bases 19000/19001 in `clearance-latched-evidence/traces.zip`.
These fifteen episodes are unused by retained sensor predictors. Reject overlap
with all previous consumed bases, record IDs and trace hashes, including ADR-0096.
Select by metadata only, never success or prediction errors.

Audit source/packet/pair identity and exact within-family duplicate hashes before
any final forecast. Blocked coverage combines one short approach with two long
recorded holds: require >=60 unique usable rows and report all three independent
bases. The earlier four-base rule concerned pooling short ADR-0096 recordings;
this distinct fixed cohort adds actual long-hold coverage. The model endpoint
remains >=20 accepted rows per usable family, unchanged. Range dropout remains
unsupported. Retain metadata and raw observations, including missing terminal
counts under the existing rules. Do not reconstruct sensors from state.

The older clearance payload identifies seed/kind/scene instead of `scenario`.
Verify its declared blocked kind, seed and obstacle metadata; attach provenance-
only scenario identity for conversion. Never alter a sensor value or action.
Reject missing interior observations and retain original archive/member hashes.

Run the frozen selected variant once on every new final row; retain the other
variant only as a paired diagnostic, with no selection change. Require all
existing qualification gates, including every usable family <=10% high errors,
>=50% usable-input coverage and no sample copying to reach row counts. Keep any
failed final result failed. These are historical recorded synthetic observations,
not globally fresh physics or field validation.

One CPU thread, 180 seconds, zero training/physical/policy queries and 32 MiB.
Pin code/cohorts before numerical work. Independent pair/window/error/selection
verification and saved-weight replay precede merge. Only a passing final receipt
permits a separate request-driven runtime integration/equivalence protocol.
No browser, service or publication starts during this work.
