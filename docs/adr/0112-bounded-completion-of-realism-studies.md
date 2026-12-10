# ADR-0112: Complete the remaining twenty realism and learning jobs

Status: Accepted within the maintainer's explicit request to do the remaining
twenty tickets under #504. Extends ADRs 0110/0111 for the following bounded work.

Keep every old numerical source, checkpoint, receipt and admission unchanged.
New code stays in `kessel_experimental`. Complete the sensor calibration/import,
fault matrix, scenario coverage, snapshot, recurrent PPO, reward probes,
multi-step world-model, matched comparison and independent qualification jobs.
Close experiments when their complete predeclared evaluation is retained, including
negative results. A failed qualification never becomes an admission or success.

Before each study, commit an exact source-bound machine-readable plan. Use one
CPU thread, no GPU, browser, socket, service, hosting or field interface. Sensor
component checks use at most 2,400 scalar samples and 1,200 analytic test-bed
substeps, with no loader or neural calls. Recurrent PPO unit checks may execute
at most 192 original synthetic loader decisions per invocation; they are execution
checks, not a new proficiency study.

The learning/comparison study has an aggregate cap of 24,576 loader decisions,
128 optimiser operations, 300,000 neural sequence rows, 1,024 teacher queries,
180 seconds inside the study process and 64 MiB of new evidence. Include all
training, validation, test, reference, imitation, reward-probe and paired assistance
work in the counters. Wall-time/decision checks occur before each bounded operation;
the parent enforces a process deadline. Retain exhausted/incomplete runs without
case replacement. Checkpoint/evidence overhead is reported separately.

The recorded world-model comparison uses the existing consumed recordings,
disjoint whole-trajectory/scenario/seed partitions and explicit diagnostic reuse.
Cap it independently at 96 optimiser operations, 100,000 sequence rows, 120
seconds and 32 MiB. Compare one-step and three-step objectives with equal data,
initialisation, optimiser operations and forward-row allowance. Teacher-forced
and open-loop results remain distinct. Retain all ensemble members and raw
family/event/interval errors; tune refusal thresholds on validation only.

Reserve new qualification identities before executing them. Audit all available
tracked evidence and nested recorded metadata, not just file names. Report the
scope and any unexamined inputs. The final gate must fail if untouched provenance,
complete declared cases, budgets, physics, outcomes or prediction criteria are
unverified. No failure permits tuning on final data or inherits old admission.
Actual machine calibration and field accuracy remain unsupported without recordings.

Select RL checkpoints using validation alone. Training seeds are 7, 19 and 43.
Compare curriculum+shaping, no-curriculum and no-shaping at identical allocation;
retain raw full-task delivery separately from prepared-stage/shaped returns.
All final controller comparisons use identical original full-task initial states,
observations, 0.1 s decisions and 600-decision limits. Count imitation teacher cost.
No controller is promoted without useful full-task benefit and no safety regression.

Shadow and action-ranking arms receive the same five candidate actions and
per-decision prediction allowance. Freeze candidate offsets, validation refusal
threshold and ranking before execution. Require no worse outcomes/collisions and
at least 10% median cycle reduction among paired successful deliveries, otherwise
retain no demonstrated benefit. Do not activate an experimental model in the
admitted runtime. Human visual reviews #351/#385 and publication remain open.
