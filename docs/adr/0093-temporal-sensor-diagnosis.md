# ADR-0093: Temporal geometry and load diagnosis

Status: Accepted for the request to continue sensor repair. All earlier failures,
weights, sources and live runtimes remain frozen. ADR-0092's former holdouts are
now consumed development recordings; do not reuse them as fresh qualification.

The remaining errors concern moving local geometry and noisy load under impaired
range. Diagnose a fixed six-sample causal window (current plus five previous
0.1-second samples). Break windows at recording identities, sequence/time gaps
or unavailable command history; pad absent past slots, never interpolate or read
future rows. Use the existing 196-recording training set and both thirteen-case
consumed holdouts, with complete source hashes and chronological window indices.

Compare the frozen repaired predictor with a six-sample least-squares load trend
and two fixed geometric baselines. Reconstruct sample positions using observed
pose/articulation/boom and declared sensor mount calibration (rear pivot 1.8 m,
front reach 1.6 + 1.2 cos(boom) m, 0.75 m local-grid spacing). These known
calibration priors are not learned perception or access to simulator geometry.
Predict the next sample locations using the frozen repaired model's proprioception
only, without any physical state, pile, origin, cell grid or density input.

Use fresh valid observed heights only. Select three closest temporal samples
with squared-distance plus 0.0025 times sample age-in-decisions cost. Compare
nearest height with inverse-distance-weighted height from those same neighbours.
Report their errors and support distance/age/contrast, including missing inputs.
Load trend is the unweighted linear least-squares extrapolation of available
observed loads to the next decision, clipped only to the rated 0..3500 kg range.
Keep raw next-observation targets and original limits; do not denoise targets.

This is a deterministic consumed-data diagnosis, not model or threshold selection
on a new holdout. One CPU thread, 90 seconds, zero training/physics/policy queries,
16 MiB retained output. Pin source before execution; retain aggregate, family and
regime errors. Choose one subsequent fixed design through a separate protocol
before opening additional recorded holdout sensors. No browser or service starts.
