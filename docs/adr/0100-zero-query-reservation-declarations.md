# ADR-0100: Retain and recognise zero-query reservation declarations

Status: Accepted within the existing acquisition scope. Supplements ADR-0098
and ADR-0099. No model, cohort, outcome or acceptance gate changes.

The incremental audit stopped before any physical or policy query. Its only
hit is the historical `reservation-attempt-1.json` from ADR-0085, Git blob
`ba7e6dd4ec7b9f6d090578c6b65993e1c3f19cca`. That receipt contains initial-state
identities and zero policy queries. Its only error was the already documented
literal packaging fixture. Its initial identities equal the later verified
reservation. It contains no observations from a rollout. Recognise that exact
hash as a declaration alongside the original verified reservation.

Preserve the stopped incremental audit at
`sensor-fresh-recording-audit-aborted`. Its screened identities and diagnostic
hits are also declarations, not consumed rollouts. Verify both retained
attempts have no cases and zero physical, planner and replay counts, then pin
every file in that second receipt by SHA-256 as a permitted declaration.
Do not ignore a directory by name, permit another hash, suppress other hits or
reuse the rejected audit as successful evidence. Rescan all remaining inputs.

The two retained attempts used 40.745871 seconds combined and zero physical
decisions. Limit the remaining parent run to 138 seconds and its worker to
132 seconds. All acquisition attempts combined must stay below 180 seconds,
16,000 physical decisions and 26 recordings. Keep every stopped receipt's
original manifest and source snapshot; verifiers resolve its original path
to the retained directory without rewriting historical files.
