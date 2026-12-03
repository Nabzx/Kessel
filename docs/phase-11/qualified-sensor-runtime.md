# Qualified sensor runtime integration

The recorded-qualified model now has a separate admission check and bounded
six-sample streaming adapter. The request-driven runtime, complete control
equivalence receipt and isolated viewer are the next integration stage. No
service is admitted or started by this core-library change.

`qualified_sensor_admission.load_qualification` independently verifies the full
ADR-0104 receipt, original gates, scope and all three checkpoint hashes.
`load_model` binds those hashes again while loading the saved weights. Failed,
missing, altered or incomplete evidence refuses admission.

`qualified_sensor_stream.SensorStream` canonicalises the actual numeric sensor
channels through the original packet adapter and retains at most six consecutive
observations/actions. New runs have independent history. Invalid input clears
history, duplicate/backwards clocks are refused, and gaps start a new prefix.
Only these numeric observations and copied applied actions reach the model.
Physical state, future observations, clearance and scenario metadata never enter
the inference features. Training and all checkpoint weights remain unchanged.

Disabled inference makes no model calls. Current range loss or unsupported
controller/family/pattern/initial-envelope context withholds prediction. Model
failure or invalid/nonfinite output returns a specific refusal and no fabricated
observation. The returned forecast cannot influence or mutate controller inputs
or actions. Issued acceptance uses current input and the frozen score threshold.
Measurement uses only the next received canonical observation; partial terminal
intervals withhold the 0.1-second error comparison without changing past acceptance.

    PYTHONPATH=training training/.venv/bin/python -m unittest discover -s training/tests_lab -p test_qualified_sensor_stream.py -v

Tests replay every complete usable ADR-0104 pair against the offline forecast
with physical stepping and state access disabled. They also cover receipt
corruption, disabled/out-of-scope/missing inputs, model failure, nonfinite output,
bounded/reset history, array isolation and partial/received-target measurement.

The passing recorded gate still covers the current fitted controller and initial
feasible synthetic envelope only. Complete range dropout, other controllers and
injected patterns cannot receive accepted forecasts. The separately retained
>=5% joint-error-improvement flag remains false. No field validation, browser,
service, default walkthrough or visual acceptance changes occur. #351/#385 stay open.
