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
