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
