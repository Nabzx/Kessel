# Observed recurrent PPO execution

The subsequent [bounded learning study](learning-study/README.md) executes the
three arm/seed comparisons and final gate. This page retains the collector/update
contract; correct execution did not yield a successful learned full cycle.

Refs #529. `kessel_experimental.recurrent_ppo` collects observed numeric channels
with fixed documented physical scales, masks invalid range cells and carries
explicit previous-action/known bits and recurrent state. Neither phase nor
privileged physical state is a policy feature. This experiment uses fixed scales;
the separate adaptive-normalisation prototype remains optional, not fitted on
evaluation data.

The collector evaluates the actual final observation with its current action
history before resetting a terminated/truncated slot. Termination suppresses
bootstrap; truncation retains final-state value and stops the recursive GAE trace.
Each reset masks the old recurrent memory and previous action. Checkpoints retain
all environment arrays, physical/sensor RNG, queues/caches, hidden state, action
history, reset flags and sampling state. Interrupted collection matches exactly.

PPO minibatches contain whole environment sequences. Burn-in reconstructs the
beginning under current weights without gradients, then detaches the warmed state.
Burn-in rows do not enter the objective. Stored beginning-of-window state is a
truncated-history approximation; this is not infinite-history on-policy replay.
GAE uses the independently checked original arithmetic. Signed likelihood clipping,
KL stopping, sampled squashed-action entropy and clipped gradients train actor and
critic together. Invalid updates restore weights, optimiser and sampling state.

Four targeted tests execute only 54 loader decisions in aggregate: boundary
bootstrap/reset, exact interrupted collection, sequence/burn-in minibatches and
failed-update rollback. They pass in a bounded one-thread invocation under
ADR-0112. These execution checks do not establish a useful learned cycle or
admit a controller. New learning and comparisons require their own frozen plan.
