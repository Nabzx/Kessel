# ADR-0098: Generate bounded fresh sensor recordings

Status: Accepted by the maintainer's explicit approval of bounded synthetic
recordings. ADR-0096 and ADR-0097 failures remain failed.

## Decision

Keep every predictor weight, geometric height prior, 50% speed blend and the
ADR-0097 validation threshold fixed before acquiring observations. Freeze the
existing selection file by hash. No training, calibration, candidate selection
or outcome-based replacement is allowed on this new cohort.

Use the remaining, previously screened but unqueried bases in the verified
ADR-0084 reservation. The prospective check screens 207418..207424 and the
final check screens 207425..207431. For each of the thirteen standard families,
take the first base in its fixed pool whose original initial feasibility
certificate passes. Retain every screening result. These are fresh physical
rollouts, not fresh initial-state screening. Support is limited to the current
frozen learned linear actuator with its conventional progress, clearance and
stopping supervisor, no injected pattern, and the initial feasible envelope.
It does not repair failures on other controllers or qualify the random
generator, missing range, prepared fixtures or field equipment.

Before policy or transition queries, verify the original reservation's source
hashes and zero-hit/error receipt. Its inventory already audited these exact
initial state/pile fingerprints in float32 and float64. Reuse that immutable
inventory for identical raw blobs only. Scan all other available Git versions
and current data, Phase 11 evidence, training and local artefacts, including
nested ZIP, gzip JSON/JSONL and numerical containers, for the reserved seeds
and fingerprints. The original verified zero-query reservation itself is the
only permitted declaration hit, pinned by hash. Exclude this new output and
the original audit scratch/environment directories. Retain the incremental
inventory, reuse counts, identities and errors. Any other hit, unreadable input
or exhausted cap stops acquisition. This does not audit unretained external
experiments.

Generate at most 26 recordings, one per family per split, with the frozen
controller, normal termination and no physical replay. Retain raw observations,
commands, supervision, state and material ledgers. All selected outcomes stay
in the evidence, including failures. A hard parent deadline limits audit and
generation together to 180 seconds on one CPU thread, with at most 16,000
physical decisions and 16,000 planner decisions. The historical helper calls
the planner counter `teacher`; no imitation teacher is queried. Record actual
learned actuator calls separately. Preserve partial receipts on cap/failure.
Limit the retained acquisition artefacts to 64 MiB.

After acquisition, a separate 180-second, one-thread, zero-physics scoring
stage converts only recorded sensor values with the existing strict importer.
Retain source hashes, gap/partial-tail omissions and exact causal history
windows. Reject duplicated usable pairs and require at least 60 unique usable
blocked-path pairs per split and 20 in every other usable family. Missing range
must remain unsupported. Apply the unchanged ADR-0097 threshold and all existing
coverage, error, benefit and per-family gates independently to both splits.
Do not search thresholds after seeing either result. Only both passing checks
permit a separately frozen runtime integration/equivalence protocol. Preserve
the original failed studies and keep runtime admission false in these receipts.

Independent source/pair/window/error/gate verification and saved-weight replay
precede merge. Start no browser, service or publication. Human visual reviews
remain open.
