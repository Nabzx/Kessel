# Targeted speed repair and final recorded evaluation

All four requested recorded-data stages have been executed: coverage audit,
frozen height comparison, targeted impairment change and a separate untouched
evaluation. The model **still fails qualification**. The passing-model condition
for live admission is unmet; existing runtimes remain unchanged.

## Completed stages

1. The [recording audit](sensor-recorded-qualification.md) provides 153/71 unique
   usable blocked-path rows on disjoint validation/evaluation bases, replacing
   the earlier eleven/twelve-row evidence. No duplicated sample inflates coverage.
2. The frozen comparison selects geometric heights, preserving learned load,
   motion and all weights. Blocked-path and rubble checks pass its first held-out
   run. Impaired range fails, with speed the largest remaining error component.
3. A fixed speed-only follow-up compares equal blending of learned speed with
   causal observed-speed extrapolation, and pure extrapolation. It changes no
   other output, neural parameter, score, target or error threshold. Reused
   validation selects the 50% blend at the 90th score percentile before final
   forecasts. Pure extrapolation does not validate.
4. The [final receipt](sensor-speed-qualification-evidence/report.json) evaluates
   fifteen different historical episodes: all thirteen primary families at base
   19014, plus long blocked holds at 19000/19001. These bases and trace identities
   are unused by earlier sensor predictors and disjoint from calibration. The
   final blocked family contains 228 unique usable rows. No physical/policy
   queries, training or evaluation-driven tuning occur.

The legacy blocked recordings declare seed/kind/scene rather than a `scenario`
object. Conversion verifies their blocked kind, seed and obstacle metadata and
attaches provenance-only identity. No observed value or action is changed.
Missing terminal sensor snapshots remain explicitly omitted, never reconstructed
from physical state. Original source hashes and strict causal windows are retained.

## Outcome and remaining failures

The selected speed blend is evaluated on **6,581 accepted rows**. These are a
different cohort from previous studies; do not compare their percentages directly.

| Candidate on identical accepted rows | High errors | Speed MAE, m/s |
| --- | ---: | ---: |
| Selected 50% speed blend | 5.42% | 0.00562 |
| Pure causal speed diagnostic | 6.15% | 0.00736 |

The aggregate error fraction is below 10%, but family checks fail:

| Failing family | Accepted rows | High errors |
| --- | ---: | ---: |
| Range impaired | 373 | 23.06% |
| Rubble | 599 | 10.35% |

Blocked-path evidence now exceeds the unchanged twenty-accepted-row requirement;
the coverage problem is resolved. The speed change does not resolve the remaining
prediction failures. All original family/error/benefit/coverage gates remain
unchanged, and both failed held-out runs are preserved. No threshold is retuned
against these final labels. Averages do not substitute for per-family acceptance.

This bounded run uses one CPU thread, 6.14 seconds within 180 seconds, zero
updates/physics/policy queries and less than its 32 MiB output cap. These are
historical recorded synthetic observations, not globally fresh physics or field
validation. A further fresh-synthetic-data round is separate from these completed
existing-recording experiments.

## Verification and runtime boundary

    python3 scripts/verify-sensor-speed.py
    PYTHONPATH=training training/.venv/bin/python -m pytest training/tests_lab/test_sensor_speed_variant.py -q

Independent checks reconstruct every final causal pair, unique family count,
legacy source identity, source hash, validation trade/ranking and frozen
selection. Every saved forecast replays with simulator state/transition access
disabled; numerical tests verify that only speed changes between variants.

The offline API remains inspectable through `sensor_speed_variant.load_variant`.
The selected candidate is not connected to a live service because its qualification
receipt is failed. Browser/service starts, publication, field validation and human
visual acceptance remain outside this work. Existing visual reviews stay open.
