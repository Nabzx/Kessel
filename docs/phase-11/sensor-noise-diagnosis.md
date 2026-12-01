# Noisy load diagnosis and training coverage

The three requested audits are complete. They support a targeted noise-balanced
training repair with explicit causal stability features. The earlier failed
qualification remains failed; no runtime is admitted.

The [receipt](sensor-noise-diagnosis-evidence/report.json) uses 49,039 consumed
training pairs and the last 3,157 final pairs. It makes zero model, controller,
physical or optimiser queries. The two attempts together take 10.79 seconds
within 90 seconds on one CPU thread. The first stopped on raw-versus-canonical
range-clock comparison and remains preserved. The correction applies the
original sensor adapter before exact raw-source alignment.

## Coverage and phase findings

Only **3,245 training pairs, 6.62%**, have nonzero scene sensor noise. They include
2,591 steady-load pairs, 495 loading pairs and 159 unloading pairs. Physical
payload labels from retained raw states identify these diagnostic phases only;
they are never model inputs or training targets. Sources, actions, observations
and exact clocks are checked against every pair.

| Noisy training phase | Pairs | Saved mixture >50 kg errors | History mean >50 kg errors |
| --- | ---: | ---: | ---: |
| Steady | 2,591 | 116 | 46 |
| Loading | 495 | 123 | 462 |
| Unloading | 159 | 49 | 150 |

The same tradeoff appears in consumed final data: among 209 steady noisy pairs,
the mixture has 21 large load errors and the history mean has six. The mean
lags badly during real load changes. This supports learning a better distinction
between measurement jitter and load change, with balanced noisy examples and
explicit past-only stability summaries. It does not support replacing all load
predictions with an unconditional mean.

## Sensor noise and its limits

The source sensor adds normal load noise with sigma 20 kg at scene scale 1,
then clips to 0..3500 kg. Measured interior innovation standard deviation is
20.09 kg in noisy training data and 20.62 kg in noisy final data, consistent
with that documented law. The real mine's sensor noise has not been measured.

For the 122 previously accepted impaired-range final pairs:

- The mixture has ten >50 kg load errors, 8.20%.
- Six are noise-assisted threshold crossings: observed error exceeds 50 kg
  while error against the diagnostic physical payload is <=50 kg. These errors
  are not wholly unavoidable; reducing model error can prevent a crossing.
- A forecast given the exact next physical payload has one empirical >50 kg
  innovation error on these realised observations.
- The minimum possible clipped-normal >50 kg tail risk, even given exact next
  physical load, averages **1.02%** under the documented independent-noise law.

This last figure is a theoretical lower bound for load alone with oracle future
knowledge. It is not an achievable sensor-only forecast result, a joint-error
bound, or a replacement qualification metric. It does show that the observed
8.20% load-error fraction cannot simply be treated as the sensor-noise floor.
No target is denoised and no error/coverage/family gate changes.

## Verification and next boundary

    python3 scripts/verify-sensor-noise.py
    PYTHONPATH=training training/.venv/bin/python -m unittest discover -s training/tests_lab -p test_sensor_noise_diagnosis.py -v

Independent checks reconstruct raw sensor/physical lineage, phase labels,
fold/coverage summaries, all saved forecast comparisons and the clipped-normal
optimisation using a separate normal-CDF implementation. Tests cover boundary
atoms, interior symmetry, zero noise and the original adapter's clock handling.

The next protocol must freeze one repair before fitting: use original observed
training targets, balance noisy recordings, expose only causal stability features
at inference and retain the 177/45 fold boundary. The consumed final phase/noise
labels must not enter training or be reused as untouched evaluation. A new final
cohort, unchanged gates, separate runtime admission and open human visual reviews
remain required.
