# ADR-0110: Separate experimental realism and learning from admitted evidence

Status: Accepted within the maintainer's request for fifty new realism, RL and
world-model tickets. No existing admission or numerical result is superseded.

## Decision

Track fifty scoped jobs in `docs/phase-11/realism-learning-roadmap.json`, under
#504. Resolve the five research frontiers before their implementation children.
Keep new code in `training/kessel_experimental` and new reports under
`docs/phase-11/experimental-realism`. Importing an experimental module must never
activate it in the qualified runtime or change an old source capsule.

The next mechanics prototype is a scalar longitudinal test bed, not a replacement
loader environment. It exposes parameter provenance, payload-dependent force,
actuator state, shared hydraulic utilisation, spatial patches, conservative pile
relaxation and static stability diagnostics. It does not implement tyre contact,
granular dynamics, dynamic tipping or calibrated hydraulics. Engineering assumptions
are explicitly uncalibrated. Analytic tests establish implementation properties,
not machine accuracy. Integration into a full task needs a later protocol.

Recorded audits may read all forty existing traces. They must retain source hashes,
both forecast arms, physical versus observed variables, complete versus partial
intervals, and the distinction between delivery and accepted stopping. Report
persistence on exactly the model's scored targets and masks. These consumed traces
are diagnostic data; they cannot become untouched qualification through renaming.

RL work must distinguish the current conventional planner with learned actuator,
the phase-memory imitation network and actual PPO. Test existing GAE and PPO
against independent numerical references before changing learning code. A useful
learned full-cycle controller remains unproved. No test fixture or execution smoke
counts as a successful training study.

Sensor work versions capture/receive clocks, units, frames, validity and calibration.
Never fill missing observed channels from physical truth. Measured noise residuals
remain synthetic; adjacent observation changes are not a noise estimate. World
model inputs remain causal, and multi-step open-loop errors must be separated from
teacher-forced errors and short terminal intervals. Empirical disagreement is not
a calibrated probability.

Every numerical study must first retain a validated plan specifying exact sources,
method, consumed data identities, disjoint partitions, hyperparameters, selection
rule, outcome metrics, abort behaviour, actual decision/inference/teacher costs,
wall-time and evidence byte caps, and exactly one CPU thread. Unit and offline
recording audits start no physical rollout, inference, training, socket, browser or
GPU. Do not use this ADR as a budget for a new learning or qualification study.

Preserve #351/#385, human/native visual review, field-data requirements and
publication as separate unfinished work. Close only genuinely verified merged
ticket criteria, not all fifty because their roadmap exists.

## Basis

Existing dynamics already include payload-dependent mass, bounded tyre grip,
grade and pile resistance (`kessel_training/dynamics.py`). New code must not claim
to discover those features. The real gaps include calibration, richer contact,
sensor timing, learned planning and demonstrated useful forecast assistance.
ADRs 0038, 0059 and 0087 retain their evidence and cost boundaries.

Primary references: [PPO](https://arxiv.org/abs/1707.06347),
[underground-loader RL](https://arxiv.org/abs/2103.01283), and
[probabilistic dynamics and trajectory sampling](https://arxiv.org/abs/1805.12114).
They motivate experiments; their results do not establish Kessel's performance.
