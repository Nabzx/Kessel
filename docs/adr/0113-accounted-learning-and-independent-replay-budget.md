# ADR-0113: Account for complete learning comparisons and independent replay

Status: Accepted within the explicit remaining-twenty-ticket request. Supersedes
only ADR-0112's aggregate loader-decision allocation for the not-yet-run learning
study. The already completed world-model experiment and its failed gate stay fixed.

Freeze the learning study at 32,768 total loader decisions, 128 optimiser
operations, 300,000 neural sequence rows, 1,024 teacher queries, 180 s worker
time and 64 MiB retained evidence, one CPU thread. The parent deadline is 195 s,
including interpreter/import overhead. No new learning study has run before this
decision or source-bound plan. This is an allocation decision, not a response to
an observed learning result or a permission to retune final qualification.

Allocate eight 64-decision rollouts and one PPO epoch to each of three seeds
across three arms: 4,608 training decisions total. Share each seed's identical
initial-policy validation across arms, then evaluate each final candidate and
the validation-selected checkpoint. Complete original task caps remain 600
decisions; no quicker-failure preference enters selection. Imitation gets 256
teacher decisions and four supervised updates, with its actual cost explicit.

The maximum episode/learning allocation is 27,164 decisions including reward
probes, conventional/imitation comparisons, matched five-candidate shadow/ranking
arms, four new qualification cases and their independent action replays. The
neural worst-case allocation is 292,648 sequence rows. Qualification forecasts
only the applied action; both assistance arms forecast the same five candidates.
Neither uses a smaller hidden-history allowance to disguise compute.

Select among initial/final checkpoints using validation alone; ties prefer the
initial checkpoint. Freeze all nine selections before test. Assistance policy
selection also uses validation alone. Fresh qualification follows every fit,
selection and calibration; no subsequent numerical tuning is permitted. A failed
gate is a retained negative result, never a successful new admission.
