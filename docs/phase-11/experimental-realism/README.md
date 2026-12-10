# Experimental realism and learning

Fifty jobs are tracked under [#504](https://github.com/Nabzx/Kessel/issues/504) and
in [the dependency ledger](../realism-learning-roadmap.json). ADR-0110 isolates
new code from admitted methods and old source-bound evidence. This directory is
diagnostic and bounded experimental work. The new method fails qualification;
no new controller/model is admitted and no machine deployment is performed.

All fifty scoped jobs are complete through #555–#558 and #560–#563. The seven
sensor component gates pass, but the new RL screen has no useful full cycle,
the new predictor refuses every forecast and useful model assistance is not
demonstrated. Four final cases replay exactly but fail qualification. See
[the progress record](progress.md), [component evidence](components/README.md),
[world-model study](world-study/README.md), [learning study](learning-study/README.md),
[claims and promotion requirements](claims-and-promotion.md),
[sensor/PPO contracts](sensor-and-rl-contracts.md),
[study contracts](study-contracts.md) and
[prototype architecture](recurrent-prototypes.md). Missing target-height errors
are unavailable in the ADR-0114 corrected inspection; no gate or model is retuned.

A separate [complete-cycle imitation repair](cycle-imitation/README.md) reuses
32 archived teacher training episodes and retains three new aggregation rounds.
All four learner-only validation fits fail delivery; conditional final cases
remain unused. This follow-up changes none of the original fifty-job results.

## Mechanical fidelity decision: #505

The current reference already has payload-dependent 10,500 kg chassis mass,
force/power-limited drive, grip saturation, grade, rolling resistance, pile
resistance and bounded joint rates. `dynamics.py`, `environment.py`, `kinematics.py`
and `pile.py` define those assumptions. There is no calibrated tyre contact,
hydraulic pressure/flow model, dynamic load transfer or discrete granular contact.
The 8 by 8 height grid removes material through prescribed bucket geometry and
transfer rates. The work/effort channel is explicitly a proxy, not measured fuel.

Keep those limitations explicit. A new scalar component test bed in
`training/kessel_experimental/mechanics.py` adds serialisable actuator lag and
deadband, normalised shared hydraulic capacity, deterministic spatial patches,
mass-conserving repose relaxation and a static centre-of-mass diagnostic. It is
not wired into the loader environment. Shared capacity is a flow assumption,
not validated hydraulic power. The stability margin uses an assumed rectangular
support and omits dynamic tipping. All constants retain uncalibrated provenance.
Do not train a controller against these components as though a complete new
environment exists. Integration and calibration require a later study.

## Mechanical measurements: #507 and #509

[The reproducible report](recorded-diagnostics.json) audits every one of the forty
existing recordings, including both forecast arms. Its 8,802 saved physical states
have zero negative-material, capacity, joint, speed or mass-balance violations
under the existing version's tolerances. Maximum absolute mass residual is
3.638e-12 kg. The report retains offending-frame identities and distributions,
so future regressions do not disappear in pooled averages. It is an arithmetic
audit of saved states, not independent physical replay or real-world accuracy.

[The analytic probe plan](mechanics-probe-plan.json) fixes one command sequence
and three substep sizes before report generation. The separate longitudinal test
bed uses 1,050 integration steps, no trained policy and no environment episodes.
Position differences from the finest numerical run are 0.038728 m and 0.012895 m
at 20 ms and 10 ms, within the declared 0.05 m coarse tolerance. The finest run
is a numerical reference, not ground truth. This single smooth forward probe
does not establish convergence for impacts, reversals, contact or pile transfer.

## Sensor fidelity decision: #515

The current observable interface has fifteen numeric proprioception channels,
a 5 by 5 local height crop and its validity mask. Position is world x/y;
heading is sine/cosine; joint angles are radians; speed is m/s; load is kg;
receiver displacement is body-forward/body-left; age and elapsed clocks are s.
Height is an idealised synthetic geometric projection, not camera/LiDAR perception.
The current wrapper samples independent Gaussian noise, fixed episode load bias,
packet freshness and cell occlusion at the decision clock. It does not model
quantisation, correlated drift, distinct sampling clocks, network reordering or
real calibration. Connectivity and local sensing remain separate.

Future records require capture and receive times, per-channel age/validity,
frame/unit/calibration identity and a separate applied-command stream. Never
replace missing observation inputs with simulator truth. Current physical-state
residuals in the report diagnose synthetic sensing only; adjacent readings cannot
identify measurement noise because the machine itself moves. No real recording
has been supplied. The sensor prototype and log importer remain separate jobs.

## RL capability decision: #525

The saved control runs use a conventional task planner and guards with a learned
linear actuator. The phase-memory policy imitates teacher actions and receives
phase from an explicit state machine. Neither is end-to-end learned planning.
The separate `kessel_training/ppo.py` implements real clipped PPO; earlier execution
and unsuccessful learning receipts remain as recorded. A successful execution
smoke is not useful full-cycle RL.

Use an observation-only recurrent actor/critic as the next isolated candidate,
not privileged phase/state inputs. Fix width 32, a 16-decision sequence, gamma
0.995, GAE lambda 0.95, clip 0.2 and learning rate 0.0003 before comparison.
Keep raw delivery-v1 outcomes alongside any shaping. Compare feed-forward PPO,
recurrent PPO, imitation and conventional control on matching scene identities,
unchanged termination rules, action bounds and decision intervals.

The proposed screening allocation is three training seeds (7, 19, 43), at most
8,192 environment decisions and 30 seconds each, one CPU thread. It is a proposed
allocation, not a run authorisation or evidence. A complete executable protocol
must bind sources, full hyperparameters, consumed-data inventory and verified
train/validation/test manifests first (#546). Candidate validation and test seeds
must be audited; this report certifies no fresh seeds. Rank validation checkpoints
by full delivery rate, then mass, collisions, spill and cycle time. Final tests
run once after selection and retain failed/incomplete seeds. Count teacher,
collection, evaluation and model costs, not just optimiser steps. The recurrent
rollout, reward-exploit, curriculum and equal-budget studies remain open.

## World-model baseline decision: #535 and #536

The diagnostic compares causal persistence of the current observation with the
frozen forecast on identical complete next-received targets and masks. All twenty
forecast-enabled recordings are retained, with per-family/per-recording results
and accepted-only results separately. There are 3,025 complete pairs; eight
shortened intervals stay unscored. Empty valid-cell masks have no height error.
The scorer recomputes the old received errors and refuses any disagreement.

| All complete received targets | Frozen model mean | Persistence mean |
| --- | ---: | ---: |
| Position error (m) | 0.001825 | 0.070686 |
| Speed error (m/s) | 0.005316 | 0.024946 |
| Carried-load error (kg) | 4.140798 | 15.820541 |
| Valid-cell height MAE (m) | 0.005495 | 0.007607 |

These are descriptive means on consumed trajectories. Frames are correlated;
there is no independent-frame confidence interval or new held-out qualification.
The model has known structured priors and predicts observed numeric channels;
this does not establish a learned simulator or scene reconstruction. Prediction
accuracy does not demonstrate better chosen actions. The existing assistance
study's failed useful-benefit gate remains failed.

Next compare recurrent action-conditioned models on whole-trajectory partitions,
separate teacher-forced from free-rollout errors at each horizon, and retain
rare-event and shifted-family failures. Freeze validation-only refusal thresholds.
Empirical disagreement must not be labelled calibrated probability. Only a matched
shadow/action-ranking experiment can support a control-benefit claim.

## Reproduction

`python3 scripts/audit-experimental-realism.py --check` is a bounded stdlib-only
read of existing recordings plus analytic component probes. It hashes the source
closure and each compressed recording, recomputes received errors, and compares
the complete deterministic report. It starts no browser, socket, model inference
or original simulator rollout. New tests run in the existing numerical CI suite.
No frozen source, checkpoint, receipt, site UI or human acceptance is changed.
Hashes, counts, metadata and gate flags compare exactly. Derived floating-point
statistics allow absolute/relative 1e-12 library roundoff across platforms; a
mismatch names its first location. This tolerance does not change an old gate.
