# Qualified sensor runtime integration

The isolated runtime now executes the recorded-qualified observation model beside
unchanged control. Forty complete regression runs, with forecasts off and on for
twenty saved cases, match every controller action, raw observation, supervisor
field, physical trajectory, material transfer and outcome. This is integration
regression on consumed recordings, not fresh qualification or field validation.
The default walkthrough and its open visual reviews #351/#385 are unchanged.

## Admission and scope

`qualified_sensor_admission.load_qualification` independently verifies the full
ADR-0104 receipt, original gates, scope and all three checkpoint hashes.
`load_model` binds those hashes again while loading the saved weights. The
request-driven `qualified_sensor_runtime.Session` also requires the frozen
control admission and the complete current-source runtime receipt before serving.
Missing, failed, altered or incomplete evidence refuses startup before binding a
socket. The HTTP API and CLI have no verification bypass.

Forecast scope remains the current fitted controller, twelve usable synthetic
families, no injected pattern and the initial feasible envelope. Complete range
dropout, reference control, injected patterns and prepared holds withhold
forecasts while the existing controller and guards continue. Practice seeds
remain 19000–19999. Unsupported practice runs can fail; the recorded gate does
not qualify every generated environment. The initial physical admission uses
privileged synthetic checks, separate from observation-only forecast features.
The >=5% joint-error-improvement flag remains false and all earlier failures
remain preserved.

## Causal forecasts and received errors

`qualified_sensor_stream.SensorStream` canonicalises numeric sensor channels
through the original packet adapter. Each run retains at most six consecutive
observations and copied applied actions. Invalid input clears history;
duplicate/backwards clocks are refused, and gaps start a new prefix. Only the
three numeric observation channels and action history enter the model. Physical
state, future observations, clearance, seed and scope metadata never become
inference features. Training and checkpoint weights remain unchanged.

Inference runs before the physical step. Disabled inference makes no model calls.
Missing range, unsupported context, malformed input, model failure and invalid or
nonfinite output produce specific refusals without fabricated observations. Model
arrays cannot mutate control inputs or actions. Forecasts never choose actions.
Issued acceptance uses only current input and the frozen empirical score threshold
0.508733245991731. This score is not a confidence probability or a new error head.

After the step, comparison uses the next canonical received sensor observation.
Position, speed, carried-load and valid local-height errors are shown separately
from input-gate acceptance. Accepted forecasts can still have high measured errors.
Short terminal intervals and invalid targets withhold the 0.1-second error claim;
they never revise previously issued acceptance. Predicted local observations do
not constitute a predicted global mine or material map.

## Isolated view and export

The optional service can be started manually from the repository root:

    env PYTHONPATH=training OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 training/.venv/bin/python -m kessel_lab.qualified_sensor_runtime --port 8098

Then visit `http://127.0.0.1:8098/docs/phase-11/qualified-sensor-demo/`.
Implementation and verification started no service or browser. Existing simulator
ports and views retain their original implementations and evidence.

The view reuses the executed loader scene and instrument rail. Start a new run
with forecast computation enabled or disabled. A separate visibility toggle shows
an amber forecast pose only for accepted, in-scope, complete-horizon comparisons;
solid geometry always shows executed physics. A measured miss stays visible.
Status, empirical score/threshold, six-sample history and received errors remain
visible beside control state. The view refuses an unqualified service identity.

Run, pause, single-step and export retain run-ID, decision-counter, playback-epoch,
same-origin and request-size checks. Export confirms pause first and downloads
raw current/next observations, applied actions, forecast channels and validity
probabilities, history times, acceptance/refusal, original scores, measured errors,
source scope and checkpoint/qualification/runtime hashes. Exports are copied and
cannot mutate the running session. They explicitly record no machine commands
and no forecast influence on actions.

## Retained checks

[ADR-0105](../adr/0105-qualified-sensor-runtime-and-inspection.md) freezes the
integration protocol. The receipt under `qualified-sensor-live-evidence/` retains
forty complete traces from thirteen ADR-0104 recordings and seven earlier
controller/fault/hold recordings. All twenty outcome checks pass in both modes.
All 3,025 complete usable recorded pairs match offline streaming predictions.
Eight shortened terminal comparisons are withheld. The model was called 3,033
times across the enabled runs; disabled and unsupported cases made no model calls.

The study used 8,762 physical decisions against a 16,000 cap, 85.16 seconds in the
worker against 172 seconds, and 87.77 seconds in the parent against 180 seconds.
It used one CPU thread, zero training, zero physical replay, zero assisted actions,
zero sockets and zero browsers. No numerical experiment needs rerunning to inspect
the saved evidence.

    python3 scripts/verify-qualified-sensor-runtime.py
    node --check docs/phase-11/qualified-sensor-demo/viewer.js
    node --test scripts/tests/qualified-sensor-presentation.test.mjs scripts/tests/qualified-client.test.mjs
    env PYTHONPATH=training OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 training/.venv/bin/python -m unittest discover -s training/tests_lab -p 'test_qualified_sensor_*.py' -v

The independent verifier checks current source/checkpoint binding, saved control,
causal history, acceptance, received-target errors, material conservation, parity
and resource accounting without stepping physics. Tests also cover inference
failure, malformed output, invalid sensors, receipt corruption, copied exports,
reset/stale requests and normal runtime admission without binding a socket.
Presentation tests cover measured misses, refusals, incomplete horizons and
independent inference/visibility settings. Browser, GPU and human visual acceptance
are outside these checks; #351/#385 remain open.

[Offline trace review](qualified-sensor-trace-review.md) checks later downloaded
exports without starting the simulator. It separates exact retained-member bytes
from internally consistent receipt references, retains unfinished outcomes and
measured misses, and audits all forty saved traces without new inference or physics.
