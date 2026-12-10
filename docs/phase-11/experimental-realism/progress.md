# Realism and learning completion

All fifty scoped tickets under #504 are complete. The final twenty implement and
execute the planned sensor, recurrent RL, multi-step world-model, comparison and
qualification jobs. A completed negative experiment is retained as a failure:
there is no new admitted controller, useful learned full cycle or model-control
benefit. Broader Phase 11 proficiency, field and human acceptance remain open.

## Checked implementation merges

| Batch | PR | Exact checked head |
| --- | --- | --- |
| Initial mechanics and recorded diagnostics | [#555](https://github.com/Nabzx/Kessel/pull/555) | abfe8729e6674e55da660025f9365e6eb1add408 |
| Initial sensor faults and RL oracles | [#556](https://github.com/Nabzx/Kessel/pull/556) | 3b5c9a5a63bd3dcd600f9382ea0d77066e3c1dce |
| Initial study/evidence contracts | [#557](https://github.com/Nabzx/Kessel/pull/557) | 360369c6f0e00b5193475513947097dd87db56f3 |
| Recurrent prototypes and causal windows | [#558](https://github.com/Nabzx/Kessel/pull/558) | 11cca45da2ca66e94080f7deaec6bc84194e296b |
| Calibration/import, fault matrix, coverage, replay and export | [#560](https://github.com/Nabzx/Kessel/pull/560) | cb5bb31a9d677d4954b96d8bfaad8b90c852016f |
| Recurrent PPO collection and updates | [#561](https://github.com/Nabzx/Kessel/pull/561) | a5ff3faa84e92fc35e9a178f538b68cfccda583e |
| Matched multi-step ensemble diagnostics | [#562](https://github.com/Nabzx/Kessel/pull/562) | c26647a5742bd589f72f0bc4517e18a87bcb73c4 |
| Learning comparisons, new final gate and received-error correction | [#563](https://github.com/Nabzx/Kessel/pull/563) | 7eb78eefc7e1006c4c45bc05d1fb26002aaef213 |

Both push and PR static/numerical checks passed at each exact head before merge.
The final implementation CI passes **418 numerical tests**. Local full numerical
verification passed 412 with one optional-dependency skip before the final added
empty-target test; that test passed separately. All **24 stdlib script tests**
pass. Current-source, artifact, budget, calibration, selection, reservation,
trace, package and corrected received-error checks pass without rerunning studies.
Original admitted numerical source/weights/receipts remain unchanged.

## Empirical results

The seven frozen sensor component cases pass. Training-only affine calibration
and the strict numeric-log importer work on declared synthetic fixtures. The
actuator/sensor/RNG test bed resumes exactly. These do not calibrate hardware.

The world-model study retains six matched one-step/three-step members and all
96 updates. It charges 43,104 sequence rows, zero loader decisions and about
2.12 s worker time. Three-step load error is slightly lower on consumed diagnostic
data, but **no refusal threshold passes** the fixed coverage/error rule. All
test predictions remain refused. Intervals and disagreement remain unqualified.

The learning/comparison study charges 8,873 total loader decisions, 76 optimiser
operations, 60,096 neural sequence rows and 256 teacher queries. Worker time is
29.72 s and parent time 31.27 s, one CPU thread. Each of nine arm/seed runs gets
512 training decisions. Validation selects the untrained initial checkpoint in
every case; selected policies and imitation collide with no delivery. The matched
conventional reference succeeds. There is **no useful model-assisted benefit**.

Four reserved final cases complete and independently replay exactly, with
declared invariants satisfied. They fail task and predictive gates. **Overall
new method qualification fails and no admission is granted**. The available-
evidence reservation covers 2,775 paths and 8.354 GB of decoded nested history;
unknown external history is not certified. These final cases are now consumed.

ADR-0114's read-only inspection withholds 396 world-study and sixteen learning
runtime empty-range height placeholders, plus shortened horizons. No model,
threshold, control outcome or failed gate is changed. Original runs and the
complete audit/correction history remain retained.

## Remaining beyond these fifty scoped jobs

The subsequent [#565 complete-cycle observed imitation study](cycle-imitation/README.md)
finishes 240 updates and three aggregation collections within its frozen caps.
All four independent validation candidates time out with no delivery. The final
candidate carries 1,198 kg but does not finish the task. The reference succeeds;
both conditional final seeds remain unused. No qualification or admission follows.

Useful learned full-task control, successful new qualification, calibrated
machine physics/sensing and actual field data remain unresolved. Changed methods
need new source-bound plans and untouched final identities. See
[claims and promotion criteria](claims-and-promotion.md) for exact evidence gaps.
Human visual reviews #351/#385, native M1/browser/accessibility acceptance,
screenshots, hosting, publication and release stay open. No browser, GPU context,
service or field-control interface was started for this batch.
