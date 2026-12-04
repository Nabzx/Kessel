# ADR-0106: Review qualified sensor exports without running the simulator

Status: Accepted within the maintainer's request to continue bounded repository
work with regular commits, pushes and checked merges.

The isolated runtime exports observations, applied actions, forecasts, measured
errors and receipt references. Its existing independent verifier checks the fixed
forty-run capsule. Add a separate read-only CLI to review a downloaded export or
one retained capsule member without starting inference, physics or a service.
Keep all ADR-0105 numerical sources, weights and receipts unchanged.

Accept repository-local JSON or gzip JSON with strict duplicate-key/nonfinite
rejection, a 16 MiB compressed/decoded cap and at most 1,001 frames. Reject path
escapes, oversized inputs and ambiguous archive members. Read no user-provided
paths from trace metadata. Validate current receipts independently before using
their source, checkpoint, threshold and scope references.

Check observation/action shape and bounds, clocks and consecutive history,
current-only acceptance and refusal rules, model-call counts, forecast shape,
source labels, rendered pose, received-target error arithmetic and partial-horizon
withholding. Check physical-state continuity, material ledger and applied-action
agreement using recorded values only. Preserve measured misses, rejected forecasts,
partial intervals, incomplete runs and safe holds separately from deliveries.
Support exports paused before the first decision and during a run. Report outcome
and completion as recorded, without treating an unfinished evaluation as a failure
or a passed gate. Refuse structural inconsistencies rather than repairing data.

An exact raw-byte match to a member of the verified runtime capsule may be labelled
as that saved member. A later downloaded trace can only have internally consistent
values and matching receipt references. It is not authenticated by those hashes,
nor independently replayed, freshly qualified or hardware-validated. A semantic
copy with different bytes stays outside the exact saved-member identity.

Print a compact JSON summary containing input SHA-256, lineage status, completion,
case, decisions, forecast availability/acceptance/refusal counts, separate measured
and accepted-only error summaries and partial comparison counts. Scores remain
empirical values, never confidence percentages. Add a derived audit of all forty
existing traces and automated corruption, arithmetic, incomplete-run and CLI tests.
Run no new experiment. Keep visual reviews #351/#385, publication and field
validation open.
