# Read-only reservation scan correction

The initial scanner at f609a23 exhausted its bounded read-only scan allowance.
It certified no reservation and produced no numerical study or new trajectory.
Its initial exception did not distinguish which combined resource condition
triggered, so no exact cost is inferred from that failed invocation.

The corrected scanner retains precise incomplete counters and no reserved seeds
on failure. It obtains the baseline tree's file identities in one Git call and
examines identical nested content once by SHA-256, retaining each alias. Baseline
bytes still have to match their Git blob identities. These changes avoid repeated
work without excluding any distinct available evidence. The same 90-second,
4 GiB decoded-byte and 100,000-member caps remain. No learning or qualification
has consumed the proposed final cases before the corrected audit.

The deduplicated scan also stopped at its unchanged wall cap, after examining
1,411,394,315 decoded bytes and 9,942 members in 90.155 seconds. The incomplete
receipt reserves no seeds. A second correction stops searching compressed
payload bytes as though they were numeric metadata: all archive members, names
and comments are still examined after decoding. Text uses decimal/underscored
number encodings; binary arrays keep integer/float byte searches in both endian
orders, including decoded Unicode/object NumPy metadata. This removes false
compressed-byte coincidences and redundant work without dropping evidence.

That full-scope invocation reached the 4 GiB decoded-byte cap in 71.407 seconds,
at 4,296,826,170 bytes and 23,333 members, still reserving no cases. Available
nested evidence exceeds a single invocation's allowance. The final audit uses
four serial, disjoint path-hash shards. Each keeps the same 90 s/4 GiB cap and
one CPU thread. An assembler requires all four exact-scope receipts, checks their
union against every eligible baseline and local evidence path, and reserves only
seeds with no occurrence in any shard. No path is omitted or chosen by outcome.
All incomplete attempts remain recorded; no scenario was executed during audit.

The four-shard byte scan completed over 8,353,959,770 decoded bytes and all
2,775 eligible paths, but conservatively rejected every proposed seed. Inspection
showed textual hits embedded in fractional mantissas, not integer seed tokens.
The original complete empty reservation and shard bytes are retained in
`reservation-byte-scan.zip`. The corrected text matcher requires numeric token
boundaries, including underscored source literals, while binary/NumPy/pickle
checks remain unchanged. It is rerun over the same complete scopes before any
case execution. This corrects identity parsing, not a performance-based choice
or a change to an experimental outcome.

The semantic scan completed its first three shards without any seed matches.
Its fourth shard failed its time allowance while processing local test artifacts;
it was not accepted. An unused compressed-container byte search was still being
computed before its result was discarded. Removing that computation changes no
identity semantics. The compatible scanner hashes are explicitly recorded so the
three completed receipts stay untouched; only the incomplete shard is retried.
The assembler additionally rejects any receipt over its time/byte/member caps.
