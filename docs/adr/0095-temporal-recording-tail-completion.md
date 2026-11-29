# ADR-0095: Complete temporal evaluation without inventing terminal observations

Status: Accepted packaging erratum to ADR-0094. Keep its failed validation,
weights, confidence network, threshold, selection and qualification rules fixed.

The first temporal run completes all 5500 updates and validation, selects neither
model nor threshold, then rejects evaluation with `KeyError: 'observation'`.
The thirteen older evaluation recordings contain a final state-only display
snapshot; no sensor observation was recorded there. Keep this failed capsule at
`sensor-temporal-evidence/`. Do not retrain or repair external sensor packets.

Complete the exact scheduled evaluation once in a separate capsule. Remove only
a trailing frame that has no observation and no action, retaining the complete
original hash/source and an explicit omitted-missing-terminal count. Reject
missing observations anywhere else. Then use the unchanged strict converter,
including its separate partial-terminal interval rule. Do not reconstruct sensor
values from physical state, turn an incomplete final interval into a target or
interpolate. The source's final available observation may be the last prediction
target; a command without a recorded subsequent observation is not a pair.

Load the existing weights and original frozen selection before opening any
evaluation sample. No optimiser/physics/policy query, no recalibration and no
selection change. Preserve original training/validation inputs and file hashes as
the preceding capsule, not overwritten data. Pin the completion code and manifest.
Use one CPU thread, a 90-second wall cap and 32 MiB output cap. Retain all four
methods, raw errors, family/regime results and window indices. Numerical/static
verification must check both the failed packaging receipt and this continuation.

Validation's blocked-path recording has only twelve rows, below the unchanged
twenty-row family minimum. Report insufficient coverage separately from observed
model errors. Impaired range also exceeds its error limit; never claim that
correcting the recording tail fixes either qualification problem.
