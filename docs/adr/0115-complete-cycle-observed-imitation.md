# ADR-0115: Test complete-cycle observed recurrent imitation before more PPO

Status: Accepted within the maintainer's request to keep working on the retained
learning failures. No old source, weight, receipt, gate or admission is superseded.

## Evidence and scope

The last imitation baseline has 256 teacher queries and four updates; two saved
successful reference cases take 361/367 decisions. No PPO curriculum arm advances
beyond fill, and validation selects initial weights for all nine candidates.
These facts do not isolate a single cause of failed learning.

The historical phase-memory study already provides 32 completed teacher training
episodes (12,077 decisions), with 31 deliveries and one failure. Its physical
kernel/controller sources match the current files. Preserve the earlier 96/96
explicit-memory and 54/96 memoryless results. This new method tests a learned GRU
memory instead of supplying the conventional five-state phase input. It is
imitation learning, not new PPO proficiency or learned-world-model control.

Reuse all 32 original teacher members, including the failure, after source/hash
and feature/action alignment checks. Only their 65 numeric observed features,
previous applied commands and known bits enter the network. Phase, seed, physical
state and outcome labels are not input features. Sampling weights may use current
teacher action labels for supervised tip-command weighting; no phase is queried.
Read no historical validation/final member as training data.

Fit the existing 32-unit recurrent actor with complete variable-length episode
backpropagation. A packed native GRU call is equivalent to its causal runtime
unrolling when each batch slot is one episode. Padding carries no action loss.
This avoids training later phases from artificially reset short histories.
Keep fixed physical scales and Adam 0.001, gradient norm 1.0. Weight teacher tip
commands (bucket command < -0.5) four times in the supervised loss. This is a
declared intervention, not an isolated causal comparison against the old recipe.

## Frozen allocation

One configuration and training seed 7. Initially fit 96 updates, then three
training-only dataset-aggregation rounds on consumed training seeds 7, 19 and 43.
At each visited state query the observation-only reference once; apply teacher
commands with probabilities 0.75, 0.25 and 0, otherwise the learner mean action.
Stop an episode at its actual boundary, at most 600 decisions. Retain all failures
and actual applied commands. Refit 48 updates after each round using aggregate
complete episodes, two episodes per update. No episode replacement or PPO follows.

The study caps at 8,192 new loader decisions, 256 optimiser operations, 300,000
neural sequence rows, 1,800 training teacher-label queries, 180 s worker time and 32 MiB
retained evidence, exactly one CPU thread. The actual schedule has 240 updates;
its full worst-case neural allocation, including two initial teacher-forced
audits and closed-loop evaluation, is below 300,000 rows. Parent deadline 195 s.
Record historical teacher costs separately. Save progress/weights/optimiser/RNG
and retain incomplete results at exhaustion. Commit an exact plan before execution.

An isolated reference validation comparator may execute at most 600 additional
reference-policy calls, included in the loader cap and reported separately.
Its observations/actions never enter the learner dataset. The initial fit samples
two archived episodes per update; later fits sample one archived episode and one
aggregated learner episode. This retains complete-cycle rehearsal while giving
short failed learner trajectories explicit coverage.

## Selection and untouched cases

Use remaining reserved seed 9000139 only for development validation, after checking
the previous method consumed 9000101/9000127 and no executed current record used
the newly assigned seeds. The original audit bounds unused status to available
evidence, not unknown external history. Do not repeat the multi-gigabyte scan.
Evaluate the conventional reference once for validation feasibility, and learner-
only candidates after the four fits. Select validation delivery, delivered mass,
no collision, spill, successful cycle and earlier exact tie, in that order.

Only if a candidate delivers >=2,000 kg from empty with no collision and the
reference feasibility check passes may final cases 9000161/9000181 be queried.
Freeze selection first. Final evaluation is learner-only, original randomised
nominal tasks, at most 600 decisions each. Independently replay applied commands.
If validation fails, report the failure and leave final cases unused. No final-
based selection, fitting or additional trial. Even two passing nominal cases
provide no broad qualification, field validity or inherited runtime admission.

No browser, GPU context, socket, service, hosting or machine interface. Preserve
human visual holds #351/#385. Successful teacher-assisted training trajectories
must never be presented as learner-only successes.

Primary basis for dataset aggregation:
[Ross, Gordon and Bagnell](https://arxiv.org/abs/1011.0686). Its published guarantees
do not establish performance of this bounded Kessel experiment.
