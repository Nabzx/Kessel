# Consumed evidence, partitions and bounded study contracts

This records the initial contract/inventory stage. Later bounded studies and the
separately audited final-case reservation are in [the completion record](progress.md).
Those final cases are now consumed and their method qualification failed.

Refs #537, #538, #545–#547 and #549. This work validates future study inputs and
provides descriptive statistics. It executes no trainer, simulator or model.

## Existing evidence

The inventory hashes 965 existing tracked evidence/receipt files totalling
642,750,232 bytes. It covers Phase 11 JSON/JSONL, archives, compressed traces,
array datasets, weights, ONNX models and digest files. The new experimental
directory and roadmap are excluded to avoid a circular inventory. Regular files
are streamed with a 1 GiB total, 96 MiB per-file and 2,048-file cap. Small standalone
JSON seed references are retained; archive members are not parsed. References
are clues, not proof of episode execution or unused status. All entries are
explicitly consumed or unresolved; **zero unused reservations are certified**.

Recompute with `python3 scripts/inventory-experimental-evidence.py --check`.
Each compressed source has a byte hash. Normalised JSON hashes and scenario
identities in the separate all-forty recording report prevent confusing the
forecast arms with forty independent scenes. Historical reservation receipts
remain authoritative only for their own original methods and protocols.

## Dataset and sequence contracts

`qualification.validate_splits` requires non-empty train, validation and test
manifests of complete trajectories. Every entry records trajectory, scenario,
seed, source hash and prior-use state. Shared trajectory/scenario/seed/source
identities across partitions fail, including renamed source aliases. A consumed
source cannot claim unused status. Unknown sources remain unresolved. Fresh
evaluation additionally requires caller-supplied independently verified unused
reservation hashes; this validator does not manufacture or authenticate that
registry. A diagnostic-reuse flag permits explicitly consumed evaluation without
granting a fresh qualification. The inventory currently permits no fresh study.

`sequences.windows` constructs bounded past-observation histories, aligned
previous applied actions and the current proposed action. Targets are separate
next-received numeric observations. Inputs contain neither physical state nor
phase/seed/family/qualification metadata. Validity masks remain part of the
65 numeric observation channels. Initial prior action is null, not fabricated.
Warm-up, clock gaps, explicit terminal/reset boundaries and shortened horizons
are excluded with counters. The current implementation emits one-step training
targets; multi-step free-rollout training remains #540.

`scripts/verify-experimental-sequences.py --check` also recomputes all forty
source-hashed sequence datasets without fitting anything. It retains 8,542
six-observation windows, excluding 200 warm-up decisions and twenty shortened
terminal intervals. These twenty include both forecast arms and all contexts;
they are a different denominator from the eight available-model comparisons
withheld in the forecast audit. The sequence-content hashes and exclusions are
retained in `sequence-audit.json`, with no seed/family/phase/physical-state input.

## Pre-registration and integrity

`qualification.validate_plan` checks a versioned source-bound plan with a method,
complete dataset manifests, fixed hyperparameters, named metrics, a validation
selection rule and stop-with-incomplete/no-replacement behaviour. Sources can
include code, lockfiles, datasets, checkpoints and result receipts. Paths must
remain inside the repository with no symlinks, missing files or hash changes.
This is integrity against declared hashes, not authenticated origin or automatic
proof that a caller declared every dependency.

Every budget must declare decisions, updates, model rows, teacher queries,
wall seconds, evidence bytes and exactly one CPU thread. Per-plan upper bounds
are 32,768 decisions, 256 updates, 300,000 model rows, 100,000 teacher queries,
180 seconds and 96 MiB. Zero work counts are valid for diagnostics; wall/evidence
caps must be positive. Validation never starts a study or enforces a running
process's consumption. Future runners must validate first, enforce these caps
during execution and report actual overhead. No future study has been run here.

## Independent statistical units

`wilson` reports episode-count uncertainty, including empty subsets as null.
Its independence assumption is explicit; correlated episodes from the same
training seed need seed-level treatment. `paired_bootstrap` resamples matched
caller-declared independent episode or seed identities, computes candidate minus
reference differences and uses a deterministic resampling seed. Empty/single-pair
subsets have no interval. Work is capped at one million pair draws. This API
cannot infer independence from a dictionary key and never accepts frames as
independent evidence by implication. The existing 3,025 pairs remain descriptive
correlated transitions, not 3,025 independent experiments.

Tests reject source tampering, path escapes, false unused claims, partition
aliases, unmatched comparisons, excessive budgets, non-finite hyperparameters,
cross-boundary histories and leaked future inputs. Machine calibration,
recurrent training, fresh reservations, empirical control benefit and final
qualification remain separate open tickets.
