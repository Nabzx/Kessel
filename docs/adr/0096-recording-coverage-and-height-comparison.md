# ADR-0096: Coverage audit and frozen height comparison

Status: Accepted for the 30 November request to complete recording coverage,
height comparison, impaired-range repair and held-out evaluation. Earlier sources,
weights and failed results remain immutable. A passing recorded gate is required
before any new live integration.

## Recording coverage before prediction

Use existing recorded synthetic traces only. All bases in previous sensor-study
dataset metadata are consumed. Freeze two disjoint cohorts from report metadata:

- Validation: the thirteen primary, unpatterned `learned_linear` evaluation
  recordings at base 19024 in `collection-coverage-evidence/traces.zip`, plus
  `phase_memory-7` blocked recordings at 206200..206203 in
  `shift-evidence/traces.zip`.
- Evaluation: all thirteen families at each of 19010/19011 in the train split of
  `working-policy-refit-evidence/trajectories.zip`, plus `phase_memory-7` blocked
  recordings at 206204..206207 in `shift-evidence/traces.zip`.

These 17/30 historical recordings are unused by retained sensor predictors, not
globally fresh physics or field data. Do not select on task success or prediction
error. Retain all scheduled cases, including failed/collided tasks. Exclude alias
copies in `failure-ranking-evidence` and alternative controllers on identical
bases. Use unchanged strict packet conversion and ADR-0095's explicit missing
terminal rule. Never reconstruct missing observations from physical state.

Audit row/usable-input counts, recording/base/trace identity, gaps and unique
sensor/action/target row hashes before any model call. Every family with usable
input needs >=20 unique usable rows; blocked additionally needs >=60 unique
usable rows from >=4 bases per split. Range dropout is explicitly unsupported.
Reject cross-split/consumed base or trace overlap and duplicate usable rows within
a family; never inflate counts by replaying copies. Preserve source hashes,
omitted-tail counts and all planned identities. Structural audit may convert and
hash evaluation signals but must perform zero forecast/error/selection queries.

One CPU thread, 90 seconds, zero updates/physics/policy/prediction queries and
32 MiB output. Freeze source and identities before opening raw recordings.

## Fixed height comparison and impairment diagnosis

Keep the frozen ADR-0094 checkpoint, learned load and motion weights. Compare
exactly two variants: original temporal height residuals, and identical load/
motion with only height replaced by the nearest temporal geometry prior. The
second variant is explicitly a hybrid with conventional geometric heights.
Reuse the original empirical score without fitting; it is not probability.
Perform no training and do not change current-input usability or error limits.

First retain component/regime results on the already consumed 19012/19013
recordings: sparse/full current visibility, return after stale range, current
range unavailable, loading/unloading, and newly visible target cells (diagnostic
only). Score position, speed, load and height separately. These diagnostics may
explain the one fixed height substitution, never alter either fixed candidate.

On validation only, compare score percentiles 10/25/50/75/90/100. Require every
existing gate: original error limits, >=100 accepted rows, >=50% usable coverage,
>=10% speed/height benefit over persistence and >=20 accepted rows with <=10%
high errors in each usable family. Select the passing candidate with greatest
accepted coverage, then lower high-error fraction, then the geometric variant
for a tie. Persist candidate, threshold and checkpoint/source hashes before any
evaluation prediction. If neither validates, persist none; retain all final
diagnostics but admit neither. Do not retune on evaluation.

Use the exact frozen candidate and threshold on every audited evaluation row.
Report common-row candidate/baseline comparisons, raw/per-family/impairment errors
and coverage, including failures. Record whether height or load drives remaining
impaired-range errors. Keep all original failed gates. One CPU thread, 180 seconds,
zero training/physical/policy queries and 32 MiB output. Saved-weight replay,
independent lineage/error/selection checks and leakage tests precede merge.
Any further component change needs a separately frozen protocol and untouched
recorded evaluation, never reuse this evaluation for qualification.
