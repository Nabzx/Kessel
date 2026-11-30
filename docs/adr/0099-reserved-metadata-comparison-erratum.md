# ADR-0099: Compare reserved metadata through canonical JSON

Status: Accepted within the authorised bounded acquisition. Supplements
ADR-0098 without changing its cohort, model, controller or gates.

The first acquisition stopped with zero physical, planner or actuator queries.
Its initial state fingerprints and certificate match. An empty `obstacles`
tuple in runtime metadata compares unequal to the saved JSON empty list.
Retain the failed receipt at `sensor-fresh-recording-aborted`; its source
snapshot preserves the rejected comparison.

Compare scenario metadata using the existing canonical JSON encoder. Keep
exact physical hashes and certificate comparisons. Test tuple/list equivalence
and changed metadata rejection before retrying. The retry keeps the same fixed
seed pools and source reservation. Its parent deadline is 177 seconds and its
worker deadline is 172 seconds. Together with the retained first attempt's
2.531511 seconds, total acquisition time stays below 180 seconds. Physical
decisions remain capped at 16,000 across both attempts, with at most 26 completed
recordings. No model predictions or parameter changes occurred.
