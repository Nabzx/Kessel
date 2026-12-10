# Complete-cycle observed recurrent imitation

[#565](https://github.com/Nabzx/Kessel/issues/565) tests a concrete repair to the
previous four-update imitation baseline: complete episodes, learned recurrent
memory, tip-label weighting and teacher corrections on learner-visited training
states. **All four learner-only validation candidates fail delivery.** This is
imitation learning, with no new PPO result, world-model control or admission.

The frozen [ADR-0115](../../../adr/0115-complete-cycle-observed-imitation.md) and
[plan](plan.json) precede execution. The [data audit](data-audit.json) verifies
32 original teacher training members against their hashes and nine matching
physical/controller source files: 12,077 decisions, 31 deliveries and one
collision. All members, including the failure, remain in the training pool.
Historical validation/final trajectories do not enter fitting. The earlier
explicit-phase imitation result of 96/96 remains a different preserved method;
the new GRU receives no conventional phase input.

The network sees 65 physically scaled observed features, the previous applied
four-command vector and its known bit. Complete packed episodes carry memory
from their real initial boundary; padding has no action loss. Native packed
training is checked against causal runtime unrolling. Sampling after aggregation
pairs one archived episode with one learner-visited episode. The teacher action
label can differ from the applied command. Only the latter enters action history.

## Retained outcomes

The reference alone delivers 2,000.603 kg on validation seed 9000139 in 359
decisions. Four learner-only candidates each run the original randomised task
from empty for the full 600-decision limit. There is no teacher fallback.

| Fit | New updates | Delivered (kg) | Carried at timeout (kg) | Spilled (kg) | Collision |
| --- | ---: | ---: | ---: | ---: | --- |
| Initial complete-episode fit | 96 | 0 | approximately 0 | 1,650.285 | No |
| After aggregation 1 | 48 | 0 | approximately 0 | 1,550.501 | No |
| After aggregation 2 | 48 | 0 | 0 | 0 | No |
| After aggregation 3 | 48 | 0 | 1,197.809 | 0 | No |

The first training collection delivers 2,015.508 kg with 255 of its 345 commands
chosen from the teacher. It is **teacher-assisted training**, not an independent
learner success. Collections two and three time out. The third applies no teacher
command but still queries labels for subsequent training. All three are retained.

The declared selection prefers round 2: all deliveries tie at zero, its zero
spill beats rounds 0/1, and the exact metric tie against round 3 prefers the
earlier checkpoint. Carried mass was not a selection metric. The
[selection](selection.json) and [report](report.json) preserve this outcome.
The validation delivery gate fails, so **final seeds 9000161/9000181 remain
unused**. Freshness means unused within the original available-history audit;
unknown external history has not been verified. No final qualification ran.

The combined changes do not isolate why this recurrent policy fails. The retained
last candidate picks up material but does not deliver; low supervised error or
partial pickup would not establish full-task proficiency. The next useful study
needs to diagnose command timing and distribution shift from these saved traces
before allocating another fit. It must retain this validation seed as consumed
development data and reserve any future final cases before execution.

## Resource and verification record

The one-thread worker uses 4,304 loader decisions, 240 optimiser operations,
218,976 neural sequence rows and 1,545 new training teacher-label queries.
The reference comparator adds 359 separately reported reference-policy calls;
historical teacher collection cost is another 12,077 calls. Worker time is
42.41 s, parent time 44.53 s, against 180/195 s caps. The saved evidence is
approximately 1.75 MB. No final replay is charged because no final case ran.

All checkpoints retain weights, optimiser and sampling state; progress and partial
state are retained too. [The file manifest](files.json) covers closed output
files, including the completed worker log. Source-bound old receipts and admitted
runtime code remain unchanged. Human visual holds #351/#385 remain open.

`python3 scripts/verify-complete-cycle-imitation.py` reads saved evidence only.
It checks source/artifact identities, complete failures, train/evaluation roles,
teacher costs, validation-only selection, conditional final allocation and exact
operation accounting. It runs no model, simulator, browser, GPU context or service.
The numerical unit checks cover causal history, packed/runtime equivalence,
padding, forbidden phase features and absence of an evaluation teacher. Mutation
checks reject omitted failures, changed selection, concealed teacher queries,
teacher-assisted success labels and unsupported admission.
