# Bounded recurrent learning and final method gate

ADR-0114 provides corrected received-error inspection in
`../corrected-received-errors.json`. Empty-range height placeholders become
unavailable; shortened horizons remain unmeasured. No model, selected checkpoint,
acceptance, control result or failed gate changes. The original run stays intact.

Refs #530–#534, #544 and #553. Source, allocation, selection and the four final
cases were committed at 577706a before the single run. ADRs 0112/0113 define
the scope. All nine arm/seed runs, initial/final/selected checkpoints, optimiser
and collector state, learning curves, failed traces and teacher costs remain.

## Actual allocation and outcomes

Three seeds (7/19/43) compare curriculum+shaping, no curriculum and no shaping
at 512 environment decisions and eight PPO updates each. One PPO epoch, four
parallel environments, sixteen-step sequences and four-step burn-in are fixed.
The no-shaping arm removes both potential differences and stage bonuses; raw
delivery reward is retained in every arm. Prepared subtask starts remain labelled
and do not count as complete task proficiency. This small screen does not give
any arm enough evidence to claim successful curriculum progression.

An identical initial validation policy is shared across the three arms for each
seed. The final candidate is selected only if it beats the initial policy on
full delivery, delivered mass, no collision, spill and successful cycle time.
Faster failure earns no preference; ties keep the initial checkpoint. All nine
selections are saved before test. **All nine select the untrained initial
checkpoint**, so their test outcomes must not be described as successful learned
control or as nine independent fitted winners. Final fitted candidates remain
in each checkpoint and their validation failures remain in the report.

| Original full-task test | Delivery | Collisions | Delivered mass |
| --- | ---: | ---: | ---: |
| Selected curriculum/shaping policies | 0/3 seeds | 3/3 | 0 kg |
| Selected no-curriculum policies | 0/3 seeds | 3/3 | 0 kg |
| Selected no-shaping policies | 0/3 seeds | 3/3 | 0 kg |
| New imitation baseline | 0/1 | 1/1 | 0 kg |
| Conventional reference | 1/1 | 0/1 | 2,024.924 kg |

The conventional reference also delivers 2,004.598 kg on validation. All methods
share original full-task initial states, sensing, 0.1 s decisions and 600-decision
caps. Their scenario hashes are retained. Training/teacher costs differ and are
explicit: the imitation baseline uses 256 teacher queries/decisions and four
supervised updates. This is a fair matched execution comparison, not equal
historical development cost or a broad controller ranking.

Per-arm intervals use the three training-seed units on a single consumed test
scene. The 0/3 Wilson interval has an upper endpoint of about 56.15%; it is not
evidence that the true success probability is exactly zero or that scenes are
independent. Paired ablations use seed-level delivered-mass differences. All
differences are zero here. Existing validation/test identities are diagnostic
reuse and remain separate from the new final cases.

## Reward and model assistance

Retained idle, oscillatory, wall-push, prepared-payload and time-limit/reset
trajectories pass the fixed exploitation checks. Delivered reward is incremental;
carried payload supplies no delivery credit. These probes verify those attempted
exploits, not every possible reward hack.

Both assistance arms predict the same five drive/bucket candidate commands with
the same ensemble, history and per-case allowance. The validation-only world-model
gate has no passing threshold, so every candidate is refused and the conventional
base proposal is retained. Here the base is the selected **untrained recurrent
policy**, not the qualified conventional planner. Both shadow and ranking arms
retain their collisions and zero successful paired deliveries. Median successful
cycle reduction is null. The fixed >=10% useful-benefit gate fails; no world-model
control benefit or safety qualification is demonstrated. No model is promoted.

## New final cases and independent replay

Before execution, the complete available-evidence audit reserved seeds 9000101
and 9000127. Four cases combine each seed with nominal and impaired-range scenes.
The audit covers 2,775 baseline/local paths and about 8.354 GB of decoded nested
evidence in four serial bounded shards. Each final successful shard is under
90 seconds and 4 GiB, using one CPU thread. Original incomplete/conservative
attempts remain in the audit erratum and archives. Scope is available tracked and
repository-local history at reservation, not unknown external/unrecorded history.

Every final case completes and its independent applied-action replay matches
saved physical state and received observations exactly. Mass residual is zero
in these four runs. They all collide with a tunnel wall after 61–64 decisions;
none delivers. The predictor still refuses all forecasts. Final gate results:

| Gate | Result |
| --- | --- |
| Complete named final cases | Pass |
| Untouched within audited available evidence | Pass |
| Independent physical replay | Pass |
| Declared physical invariants | Pass |
| Full-task outcome and collision criterion | **Fail** |
| Predictive validation, coverage and accepted-error gates | **Fail** |
| Overall new method admission | **Fail; no admission** |

The method is the original uncalibrated loader simulator plus the new observed
recurrent policy and observed residual ensemble. It does not inherit any old
controller/model qualification. A complete negative gate closes the scoped
evaluation job, not the unresolved proficiency or admission goal. No fitting or
threshold adjustment follows the final cases.

## Cost and reproduction boundaries

The worker charges 8,873 loader decisions including training, diagnostics,
comparators, assistance, final cases and replay; 76 optimiser operations;
60,096 neural sequence rows; and 256 teacher queries. Worker time is 29.72 s;
parent time is 31.27 s including imports/overhead. Retained run evidence is about
4.11 MB before the outer manifest/documentation, within the 64 MiB cap. The worker
uses one CPU thread; no GPU, browser, socket, service or field control is started.

`scripts/verify-experimental-learning-study.py` checks current source hashes,
all artifacts, equal allocations, selection rules, complete source-hashed case
traces, candidate allocation, budgets and failed gate arithmetic without new
simulation or inference. Numerical tests additionally load each saved checkpoint
with `weights_only=True` and compare selected weights to the initial/final state
and recorded controller hash. `scripts/verify-experimental-reservation.py` checks
all compressed audit receipts, exact union and immutable baseline evidence.
Historical prose/tracker and local scratch snapshots may advance after reservation;
their audited identities remain retained. It does not rerun consumed final cases.
