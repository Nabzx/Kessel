# ADR-0091: Bounded diagnosis of sensor forecast failures

Status: Accepted for the 29 November request to repair sensor-only forecasting.
Supersedes ADR-0090's prohibition on further model development only for this
separate bounded follow-up. Frozen models, studies and live runtimes stay intact.

First diagnose the consumed ADR-0088/0089 recordings and saved predictions. Treat
the previous evaluation set as consumed development data from now on; never call
it fresh again for model selection. Recompute each high-error component, movement,
loading, held/stopped and range-loss regimes using observed numeric channels and
actions only. Report persistence, causal finite-difference extrapolation and saved
MLP errors, uncertainty rejection and per-family coverage. Targets may define
diagnostic regimes but never inference inputs or admission conditions.

This diagnosis has zero simulator/policy/training queries, one CPU thread, a
60-second wall cap and 4 MiB output cap. Retain a source snapshot, input hashes,
full component/regime tables and a complete cost receipt. Do not search model
hyperparameters or inspect new holdout sensor values during diagnosis.

Select a repair design from these measured development errors, then declare a
separate fixed protocol, training/validation/unused-recording split, model budget
and unchanged error/benefit thresholds before training or inspecting holdout
observations. Existing recorded synthetic episodes are sufficient; use no field
claim. A historical recording can be unused by this sensor study without being
globally fresh physical evidence; state that distinction explicitly.

No model assistance, runtime qualification, browser, service or deployment is
part of this diagnosis. Preserve human visual reviews and existing source labels.
