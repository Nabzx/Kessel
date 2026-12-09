# ADR-0111: Bound unit checks of untrained recurrent prototypes

Status: Accepted within the maintainer's fifty-ticket realism and learning request.
Extends ADR-0110 only for isolated neural architecture unit verification.

Permit CPU forward/backward checks of new, untrained recurrent policy and sensor
dynamics modules. Each test invocation uses one CPU thread, at most 2,048
sequence rows, sixteen backward/optimiser operations and a thirty-second target.
Use small deterministic fixtures, no simulator episodes, source recordings,
teacher queries, data selection or persisted fitted checkpoints. Existing full
CI may separately run its established smoke checks under their old bounds.

The policy consumes numeric observations and explicitly known previous commands,
with per-episode recurrent resets. It receives no physical phase or privileged
state. The probabilistic predictor conditions its observed-history representation
on the proposed action. Numeric Gaussian outputs, deterministic normalised heading
and Bernoulli freshness/range masks have distinct losses and explicit limitations.
No training study, empirical predictive improvement, usable planning, calibrated
uncertainty or qualified action selection is implied by a finite gradient test.

Keep training normalisation separate from held-out evaluation. Save sufficient
statistics, masks and frozen state in a versioned checkpointable object. Existing
model weights, sources and receipts stay unchanged. The study validator and a
verified fresh-data protocol remain prerequisites for any new learning claims.
