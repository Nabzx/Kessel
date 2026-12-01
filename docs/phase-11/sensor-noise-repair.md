# Noise-balanced stability repair and recorded qualification

The requested diagnosis, coverage audit, noise analysis, fixed repair and
untouched evaluation are complete. The new **recorded synthetic gate passes**
for the declared current-controller feasible envelope. Runtime admission is
still false and remains a separate integration/equivalence task.

## Repair driven by the audit

The [diagnosis](sensor-noise-diagnosis.md) found noisy observations in only 6.62%
of training pairs. History averaging reduced steady noisy-load errors but lagged
during loading/unloading. One fixed repair adds eight past-only stability
summaries to the existing 171 load features and learns mixture weights over the
same frozen forecast, current load, history mean and load trend proposals.

The summaries are observed-load standard deviation, detrended RMS, last increment,
causal slope, positive/negative increment fractions, sample count and distance
from the historical mean. The three gates are 179 -> 64 -> 32 -> 4. Their seeds,
architecture and optimiser settings are fixed before fitting. Each batch has
128 noisy and 128 noiseless training pairs from separately bootstrapped episodes.
Noise metadata controls training sampling only; it is not an inference feature.
Only the two declared metadata columns are read from the diagnostic archive.
Physical payload/phase labels never enter fitting or inference, and next
received observed-load targets remain unchanged.

The [fit receipt](sensor-noise-repair-evidence/report.json) retains the original
222 consumed episodes, with 177 fitted and 45 reserved diagnostic episodes.
Exactly 2,250 updates take 11.26 seconds on one CPU thread within 180 seconds.
There is no architecture, seed or optimiser search and no new physics or policy
query. Other neural weights, motion, speed blend, geometric heights, usability
and empirical scores remain immutable.

| Training diagnostic | Frozen >50 kg errors | Repair >50 kg errors |
| --- | ---: | ---: |
| Fitted fold, 39,732 pairs | 391 | 340 |
| Reserved fold, 9,307 pairs | 84 | 68 |
| All noisy training pairs, 3,245 | 300 | 230 |

The old prospective cohort is explicitly reused calibration. All six score
percentile trades are retained; the highest-coverage passing trade is the 90th
percentile, threshold `0.508733245991731`. Weights and selection are frozen
before acquiring new recordings. No new model forecasts revisit either previous
failed final cohort.

## Untouched recorded result

The [acquisition receipt](sensor-noise-recording-evidence/report.json) retains
thirteen standard-family rollouts on globally unused reserved bases. The fixed
pool is 207419/207421/207422/207423/207424/207426, selecting the first initially
feasible base per family. Source/fingerprint/certificate checks and a raw Git/local
container audit precede policy or transition queries. Every ZIP is traversed;
declaration exceptions require exact verified hashes. No outcome changes a
selected case. All thirteen task/stop checks pass.

Acquisition uses one CPU thread, **3,201 physical decisions and 62.04 seconds**,
within the 8,000-decision / 180-second cap. There are 2,982 learned actuator calls,
zero physical replays and 2.27 MiB of acquisition artefacts.

The [final score receipt](sensor-noise-evaluation-evidence/report.json) contains
3,193 causal pairs. Strict conversion retains original sensor packets/actions,
partial-terminal omissions and source hashes without reconstructing sensors from
physical state. One frozen scoring pass takes 2.18 seconds with zero training,
physical or policy queries.

| Unchanged gate | Final result |
| --- | --- |
| At least 100 accepted pairs | 2,859 |
| At least 50% usable-input coverage | 94.51% |
| At most 10% joint high errors | 118/2,859, 4.13% |
| At least 10% speed/height benefit over persistence | Pass on identical accepted pairs |
| At least 20 accepted and at most 10% high errors per usable family | All twelve usable families pass |
| Finite predictions and rated bounds | Pass |

Impaired range has **9/127 accepted high errors, 7.09%**. Blocked has 3/109,
2.75%, with 109 unique usable pairs. Rubble has 33/355, 9.30%; steep has 18/204,
8.82%. Complete range dropout has no usable pairs and remains unsupported.
No family, target or error threshold is removed or relaxed.

On identical accepted rows, load MAE is **3.3499 kg against 3.8545 kg** for the
original frozen model. Joint high errors fall from 120 to 118. The separate
>=5% joint-error-improvement flag is false; this pass does not establish that
additional learned-value criterion. Do not compare aggregate error percentages
across different earlier cohorts as a paired improvement. All earlier failed
receipts remain failed.

## Verification and scope

    python3 scripts/verify-sensor-noise-repair.py
    PYTHONPATH=training training/.venv/bin/python -m unittest discover -s training/tests_lab -p 'test_sensor_noise*.py' -v

Independent checks reconstruct training/fold/stratum boundaries, bootstrap pools,
half-noisy batch counts, unchanged targets, proposal arithmetic, all validation
trades, selection timing, source packets, causal windows, unique coverage,
material ledgers, resource totals and every unchanged final gate. Numerical
replay covers all **55,514** saved training/calibration/final forecasts and all
3,201 command/supervisor decisions with physical/state access disabled. Inference
rejects noise metadata, physical payload, phase and seed inputs.

This is finite recorded synthetic qualification under the frozen learned actuator
and conventional supervisor, no injected patterns and the initial feasible
envelope. It does not admit another controller, prepared fixture, field system
or full random generator. A separate frozen runtime integration/equivalence
protocol is still required. No browser, service, public release or walkthrough
visual changes occur. Human visual reviews #351/#385 stay open.
