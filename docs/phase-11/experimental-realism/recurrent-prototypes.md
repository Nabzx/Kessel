# Untrained recurrent policy and sensor dynamics

Historical architecture checks for #527, #528 and #539. ADR-0111 permits small
CPU architecture tests. At this stage these networks had not been trained on a
task or promoted. Later bounded fits are in [the world-model study](world-study/README.md)
and [learning study](learning-study/README.md). Those studies still demonstrate
no useful learned full cycle or successful new admission.

`Normalisation` uses per-feature Welford counts, means and second moments from
the declared training partition only. Invalid values do not fit the statistics;
transformed placeholders retain a separate validity mask. Evaluation requires
frozen statistics, and a frozen object refuses further fitting. JSON checkpoints
retain all sufficient statistics and frozen state. Constant features use an
explicit scale floor. This object is not inserted into the existing policy.

`RecurrentPolicy` consumes sequences of 65 observed numeric channels, four
previous applied commands and an explicit command-known bit. A 32-unit GRU
defaults to observation-only memory, with per-slot resets before the next
observation. Initial unknown commands are masked. A separate head outputs a
four-command Gaussian transformed through tanh with the correct Jacobian in
its likelihood; the value head consumes the same observed memory. It receives
no phase, physical state, family, seed or success label. Sequence chunking
preserves carried hidden state. Recurrent PPO collection, burn-in and training
remain #529 rather than silently reusing incompatible feed-forward collection.

`ObservedDynamics` uses an independent history encoder and conditions each
forecast head on the current proposed action. It predicts diagonal Gaussian
parameters for observed numeric channels, a deterministic normalised heading,
and separate Bernoulli freshness/range validity. Missing target range cells are
excluded from numeric loss; binary validity retains its own loss. Heading uses
cosine distance rather than a fictitious calibrated angle distribution. Gaussian
outputs use bounded log standard deviations. Raw numeric means and samples
remain unconstrained and can be physically impossible; they are not accepted
renderer observations or controller inputs. Physical gates, target scaling,
multi-step objectives, ensemble calibration and empirical performance remain
open work. No ensemble or learned world simulator is implied by this prototype.

Ten targeted tests verify training-only/frozen normalisation, masked features,
checkpoint continuation, causal recurrent resets, chunk equivalence, absence of
future-observation dependence, bounded actor actions, finite likelihoods and
gradients, proposed-action conditioning, masked loss and in-memory weight/sample
reproducibility. Tiny fixture backward operations are architecture checks, not a
training study or a selected checkpoint. Models, optimiser transactions and RNG
for an actual experiment still need the frozen protocol and verified partitions.
