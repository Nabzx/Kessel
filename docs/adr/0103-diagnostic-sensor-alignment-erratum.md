# ADR-0103: Align diagnostic sensors through their original adapter

Status: Accepted within the authorised diagnosis. Supplements ADR-0102.

The first diagnostic stopped with zero model, physical, policy or optimiser
queries in 0.563669 seconds. It compared raw proprioception with canonical
recordings directly. The existing adapter recomputes range age from timestamps
and derives freshness from the valid mask, so a raw 0.1-second age can become
0.09999999999999998. Preserve that receipt and its original source at
`sensor-noise-diagnosis-aborted` without rewriting the failed comparison.

Construct the existing packet from raw recorded sensor values and apply the
same observation adapter before exact comparison of all 65 canonical values.
Do not reconstruct any sensor from physical state. Payload labels remain
diagnostic-only. Add a clock-normalisation check. The corrected worker has
an 88-second cap; both attempts combined stay below 90 seconds. No data, phase,
noise-floor, prediction or qualification rule changes.
