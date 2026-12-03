# ADR-0105: Integrate the recorded-qualified sensor model without changing control

Status: Accepted within the request to complete runtime integration, equivalence
checks and demo/export updates with regular commits, pushes and merges.
Preserves all historical sources and failed evidence.

## Admission and causal streaming

Add separate admission, six-sample streaming, runtime and runtime-receipt modules.
Never edit the frozen 8095/8096/8097 implementations or replace the default
walkthrough. Before serving, verify the full ADR-0104 recorded qualification,
all three checkpoint hashes, the existing control admission and the new current-
source control-equivalence receipt. Missing, failed, altered or incomplete
evidence refuses startup before a socket is bound. An explicit in-process
verification constructor may omit its not-yet-created runtime receipt; the CLI
and HTTP API expose no bypass.

The forecaster accepts only the three numeric observation channels and applied
action. Canonicalise through the existing packet/observation adapter, retaining
at most six consecutive samples and actions per run. Clear history on invalid
input; reject duplicate/backwards clocks, and start a new one-sample prefix after
a gap. Reset creates a new buffer. Metadata about controller/family/pattern and
initial feasibility selects recorded scope only; it is never a neural feature.
Never pass physical state, future observations, clearance, seed or privileged
admission labels to the model. Keep returned model arrays separate from control
arrays. The forecaster cannot mutate controller inputs or actions.

Forecast acceptance requires enabled inference, supported current fitted
controller, no injected pattern, a recorded-supported family, the initial feasible
envelope, usable current range, finite/bounded output and score <= the frozen
threshold. Missing range, unsupported contexts and malformed input/output suppress
the forecast with a specific reason. Model failures suppress forecasts while
unchanged control continues. Original controller rejection of invalid control
input remains intact. Disabled inference performs no model calls.

## Runtime, measurement and exports

Use the frozen conventional planner, fitted actuator, clearance/range guards and
stop/hold logic. Forecasts remain shadow observations and never affect actions.
Retain all existing control scenario options; reference control, injected patterns
and prepared holds run with forecast scope refused. Complete range dropout stays
unsupported by the model. Limit interactive seeds to the existing practice range.
Add an optional loopback-only service on port 8098, with existing same-origin,
request-size, run-ID, decision-counter, playback epoch and pause/export protection.
Start no browser or service during implementation or verification.

Predict before stepping physics and compare with the next canonical received
sensor observation. Keep issued acceptance independent of future data. Partial
terminal intervals withhold 0.1-second error claims. Invalid targets also withhold
measurement. Export current/next raw sensors, actions, history times, predicted
local channels/validity probabilities, original empirical score/threshold,
acceptance/refusal, errors, checkpoint/qualification/runtime hashes and explicit
no-action-influence provenance. Never invent a global predicted pile or mine map.
The original empirical score is not a probability or a newly fitted error head.

## Bounded control equivalence

Freeze twenty consumed regression cases: the thirteen complete ADR-0104 final
recordings, plus seven ADR-0090 recordings at practice base 19020: fitted control
on each of five nominal input patterns and prepared hold, and reference control
on nominal healthy input. Select by metadata, not outcome or new forecasts.
Execute each with forecasts off and on, for forty complete runs. Compare every
action, raw sensor, controller/supervisor field, physical state/transfer and
outcome to its immutable saved controller trace, and compare toggles to each
other. This is integration regression, not another fresh qualification cohort.

For the thirteen ADR-0104 cases, replay streaming forecasts against the saved
offline predictions on identical complete usable pairs. Verify history, current-
only acceptance, complete/partial measurement rules, model-call counts, source
labels, zero assisted actions and material conservation. Unsupported cases make
zero model calls. Unit tests also cover invalid model output/failure, stale
requests, corrupt/missing receipts, invalid sensors and read-only exports.

One CPU thread, a hard parent cap of 180 seconds, worker cap 172 seconds, at most
16,000 total physical decisions across both toggles, zero training/physical replay
and 64 MiB. Preserve completed/partial receipts on failure; do not restart physics
under a reset allowance. Independent source/trace/parity/error/accounting checks
and full relevant tests precede merge. The numerical runtime receipt covers
Python integration, not human visual acceptance or field safety.

## Isolated presentation

Reuse the established full-scene simulator and quiet instrument rail. Keep the
solid executed loader and optional amber forecast pose; never substitute predicted
global geometry. Show recorded model scope, current acceptance/refusal, score,
observed position/speed/load/local-height errors and source details. Add a per-run
forecast-enabled setting and an independent ghost-visibility toggle. Show ghosts
only for accepted, available, complete-horizon comparisons. Preserve request-driven
playback, export pause semantics, keyboard focus and reduced motion.

Keep existing charcoal/steel/ore colours, system type and tabular metrics; add no
fonts, imagery or dependencies. Validation uses pure presentation/client tests,
syntax/markup/source checks and in-process HTTP handlers without binding sockets.
Browser/screenshot review is excluded by the maintainer's standing instruction.
Keep #351/#385 and publication/release work open.
