# Experimental sensing and RL correctness

Historical first-stage sensing/oracle implementation. Follow-on calibration,
fault-matrix, recurrent PPO and bounded studies are now complete in
[the progress record](progress.md); their negative admission results stay failed.

Refs #516–#521 and #526. These components are isolated prototypes. They are not
connected to an admitted policy or forecast, and do not constitute qualification.

`kessel_experimental.sensors` accepts named scalar synthetic channels only. Its
versioned records retain SI units, world/body/scalar frame, capture and receive
clocks, original held-sample time, validity, saturation and an explicit uncalibrated
synthetic identity. Exact field checks reject privileged state, future capture
times, duplicate record identities, backwards capture replacement and mismatched
units. Missing data remains null and invalid, not zero or simulator truth.

The wrapper consumes clean synthetic values at the caller's actual clock. It
quantises to nearest resolution with ties to even, clamps to stated limits and
retains saturation flags. Fixed episode bias is separate from bounded Brownian
drift. Correlated Gaussian noise uses an exact Ornstein–Uhlenbeck transition;
white/zero noise are explicit limits. Parameters describe assumptions, not fitted
machine sensing. Heading wrapping and spatial range imagery require separate
adapters; this prototype has eight scalar channel names, not a perception stack.

Each channel has its own sampling clock and RNG. Late capture calls count skipped
slots and sample current truth once; they never backfill historical values.
Repeated reads retain the capture time. A maximum age invalidates held values.
Burst loss has separate entry/exit probabilities. Bounded delay/jitter queues
deliver due packets, discard old captures and report overflow. Packet loss never
exposes clean targets. The queue cap is shared across channels and deterministic
channel traversal can favour earlier channels when overflowing; this is a visible
diagnostic limit, not a realistic network scheduler.

Snapshots retain configuration, RNG, episode bias, drift, correlated noise,
burst states, capture schedule, pending packets, received values and counters.
Round-tripping a trusted snapshot through JSON preserves subsequent outputs
exactly in the tested process. Snapshot restore is an internal experimental API,
not an authenticated external-log importer or cross-library admission receipt.

Seventeen new targeted tests cover contracts, quantisation/saturation, bias,
bounded drift, correlation versus white noise, independent clocks, skipped slots,
stale data, burst loss, reordering, queue overflow and exact continuation. The RL
tests exercise the existing GAE implementation against an independent forward
sum of TD residual paths, including mixed termination/truncation boundaries and
discount extremes. The actual PPO update is checked against a scalar signed
clipped objective, likelihood-ratio KL and clip fraction; overflow must restore
the original parameters. Small likelihood fixtures are numerical oracles, not
trained policies or evidence of task improvement.

Run `training/.venv/bin/python -m pytest` with `PYTHONPATH=training` and one CPU
thread against `training/tests/test_experimental_sensors.py` and
`training/tests/test_experimental_rl_oracles.py`. Existing runtime modules and
their receipts remain unchanged. Calibration, fault-matrix qualification,
normalisation, recurrent PPO, new training and field evaluation remain open.
