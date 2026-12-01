# ADR-0102: Diagnose noisy load errors and training coverage

Status: Accepted within the maintainer's request for noise diagnosis, coverage
audit, noise-floor analysis and a subsequent bounded repair/evaluation.

## Diagnosis boundary

Use only consumed recordings and saved forecasts from ADR-0101. Keep its final
failure immutable and diagnostic-only. Join the original 222 training episodes
and the last final thirteen episodes to their original raw frames by recording
identity, source archive/member hash and exact observation clock. Verify raw
sensor values/actions against each pair. Read physical payload from retained
state only for offline diagnosis; do not step an environment, query a controller,
change a model or expose these labels through any inference API.

Classify physical next-load changes as steady (absolute change <=1 kg), loading
(>1 kg) or unloading (<-1 kg). Report counts, MAE and >50 kg errors by phase,
family, sensor-noise scale, fitted/reserved fold and input usability. Compare
saved mixture/frozen proposals and conventional current/mean/trend proposals on
identical pairs. Diagnose all rows and separately the previously accepted rows.
Coverage is a descriptive audit, not a new data-selection or qualification rule.

For noise, retain current/next observed-minus-physical load innovations, known
scene noise scale and bias setting. Estimate interior innovation statistics
where payload is 100..3400 kg to distinguish clipping from noise. Count errors
against the actual received target and against the diagnostic physical payload.
A high observed error with <=50 kg physical error is a noise-assisted threshold
crossing, not proof that the entire error is unavoidable.

The synthetic sensor uses independent normal innovations of sigma=20*scale kg
and clips to 0..3500 kg. For zero-bias scenes, calculate the minimum achievable
>50 kg tail probability even for an oracle that knows the next physical payload:
maximise clipped-normal probability in a 100 kg interval, considering an interval
centred on the latent load and the two boundary intervals. At nonzero bias, do
not invent its unknown realised value; mark this oracle calculation unsupported.
Report this theoretical lower bound separately from empirical innovation-only
errors. It assumes the documented synthetic noise law and perfect future latent
knowledge; it is not an observed qualification rate, a field estimate or a reason
to relax any gate. A deterministic noiseless scene has a zero sensor-noise floor.

Keep source hashes, exact paired diagnostic arrays, phase labels, fold masks,
recording metadata and all summaries. One CPU thread, 90 seconds, zero updates,
physical/policy/model queries and 16 MiB. Freeze source before numerical work.
Independent raw lineage, formulas, phase/count/metric and fold checks precede
merge. Decide and freeze the repair protocol only after this audit; do not infer
success or alter targets from the consumed final results. Runtime admission,
browser/services, publication and visual reviews remain unchanged.
