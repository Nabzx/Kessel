# Realism and learning progress

The fifty-ticket roadmap is tracked under #504. Thirty tickets are complete and
twenty remain open. Completed work stays separate
from machine calibration, empirical learning performance and fresh qualification.

Four implementation batches cover isolated mechanics and all-recording audits;
causal sensor faults and PPO/GAE oracles; consumed-data and study contracts; and
untrained recurrent policy/dynamics prototypes. Exact PR heads and acceptance
evidence are retained in realism-learning-roadmap.json.

The next learning frontier is recurrent PPO collection/minibatching (#529),
followed by reward-exploit probes, bounded multi-seed comparisons and evaluation.
The world-model frontier is multi-step objectives (#540) and ensemble diagnostics
(#541). Calibration, the fault matrix, scenario coverage and deterministic probe
replay also remain open. A running prototype has not passed those studies.

All current recordings remain consumed synthetic data. There are no newly
certified unused reservations, machine recordings or field-accuracy claims.
No browser, GPU context, service, hosting or publication was started. Human
visual reviews #351/#385 remain open.

## Checked merges

| Batch | PR | Checked head |
| --- | --- | --- |
| Mechanics and recorded diagnostics | [#555](https://github.com/Nabzx/Kessel/pull/555) | abfe8729e6674e55da660025f9365e6eb1add408 |
| Sensor faults and RL oracles | [#556](https://github.com/Nabzx/Kessel/pull/556) | 3b5c9a5a63bd3dcd600f9382ea0d77066e3c1dce |
| Study and evidence contracts | [#557](https://github.com/Nabzx/Kessel/pull/557) | 360369c6f0e00b5193475513947097dd87db56f3 |
| Untrained recurrent prototypes and sequence audit | [#558](https://github.com/Nabzx/Kessel/pull/558) | 11cca45da2ca66e94080f7deaec6bc84194e296b |

Both push and PR static/numerical checks passed at each exact head before merge.
The final Linux numerical CI run passed 402 tests. Local verification passed
396 numerical tests with one optional-dependency skip before the final additional
boundary test; that test then passed in the 14-test qualification target. All 24
stdlib script tests passed. The three deterministic reports reproduce 8,802
physical saved states, 3,025 complete forecast pairs, 965 existing evidence files
and 8,542 causal observed windows. No new training study or fitted checkpoint
was produced. Neural forward/backward calls were small fixture checks under
ADR-0111.
