# Recorded sensor qualification

The [targeted speed follow-up](sensor-speed-repair.md) completes the later
separate held-out evaluation. Coverage is resolved; impaired range and rubble
remain failed, with no runtime admission. This first comparison stays unchanged.

The recording coverage audit is complete. The fixed height comparison selects
temporal geometric heights with the existing learned load/motion weights, but
its first held-out qualification still fails impaired range. The failed result
remains intact; no runtime admission follows from this stage.

## Coverage before prediction

The [structural audit](sensor-recording-cohort-evidence/report.json) selects
17 validation and 30 evaluation historical recordings using frozen metadata.
Validation uses base 19024 plus blocked-path bases 206200..206203. Evaluation
uses bases 19010/19011 plus blocked bases 206204..206207. Each split is disjoint
from all previously consumed sensor bases and from the other split. Alias copies
and alternative controllers on the same bases are excluded.

Blocked-path coverage rises to **153 / 71 unique usable rows**, across five/six
bases. Every usable family exceeds its twenty-row minimum; range dropout remains
unsupported. The audit reconstructs all causal pairs, hashes original/converted
recordings, rejects duplicate rows within a family and retains omitted terminal
counts. It performs zero model, training, physics or policy queries. These are
historical synthetic recordings, not globally fresh physics or field evidence.

## Fixed height comparison

Only height changes between two frozen candidates: original learned corrections
versus the nearest temporal geometry prior. Learned load/motion, weights and the
empirical error score remain identical. Validation picks geometric heights at
the 90th score percentile, threshold 0.4660301626559279, before any evaluation
prediction. No training occurs.

The [held-out result](sensor-height-qualification-evidence/report.json) uses the
same 7,666 accepted evaluation rows for all comparisons. Geometric height gives
3.91% joint high errors versus 4.06% with learned height, and height MAE improves
from 0.00873 m to 0.00462 m. Every family except impaired range passes, including
blocked-path and rubble. Impaired range still has 18.03% high errors on its 355
accepted rows. This fails the unchanged <=10% family limit despite a passing
aggregate result.

The separate impairment tables identify speed as the largest remaining component
under sparse visibility/return after stale input; load contributes as well.
Future visibility/loading labels are diagnostic only, never model inputs. A
further speed-only change needs another fixed protocol and untouched evaluation
recordings. Do not retune this threshold against the failed evaluation.

## Verification

    python3 scripts/verify-sensor-cohorts.py
    python3 scripts/verify-sensor-height.py
    PYTHONPATH=training training/.venv/bin/python -m pytest training/tests_lab/test_sensor_recording_cohorts.py training/tests_lab/test_sensor_height_variant.py -q

Independent standard-library checks reconstruct every source/pair/window,
coverage count, candidate ranking, common-row comparison and component error.
Saved variants replay with physics/state access disabled. No browser, service or
public deployment is started; human visual reviews remain open.
