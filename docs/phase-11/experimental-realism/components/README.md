# Sensor, calibration and replay evidence

Refs #522, #523, #524, #548, #550, #551 and #552. The source-bound plan was
committed at 518b87c before execution. Seven fixed fault cases use identical
analytic command/truth sequences: clean, fixed bias, quantisation, correlated
noise, delay, full dropout and bounded drift. All seven meet their frozen
component limits. Full dropout correctly supplies no values; it is not a
successful prediction. This does not qualify hardware or a learned controller.

The affine calibration uses sixteen declared training-only analytic reference
pairs. Unit/frame, partition, identity and rank checks reject invalid fits.
Residuals and standard errors retain their assumptions; exact recovery of a
synthetic affine fixture is not machine calibration. The external JSONL importer
requires capture/receive mappings, seconds conversion, per-channel unit/frame
and calibration identities. Unknown/unmapped fields, duplicate/backwards clocks,
non-finite values and missing calibration fail. Imported origin is unvalidated
and unauthenticated, including when mappings claim an external source.

The documented mapping and fixture are retained in `report.json`. Use the
`calibration.import_log(path, mapping, root=repository)` API for a local log.
Only the declared eight scalar channels are supported; no real machine log is
supplied or evaluated. Raw input and mapping hashes are retained.

The combined longitudinal actuator/sensor probe resumes from a JSON snapshot
with exactly matching physical test-bed values, delivery queues, RNG, correlated
noise, dropout, clocks and counters. It executes 600 analytic substeps and 120
sensor captures including replay; the seven fault cases add 840 captures. There
are zero loader environment decisions or neural calls. Exact replay is separate
from accuracy against physical machinery.

The versioned coverage matrix retains twenty recorded case cells and two
explicitly unmeasured grip-severity cells. Configuration perturbations have named
units, severity and conditional feasibility labels. These are the declared scene
settings; randomised actual physical values remain in the source recordings.
Unidentifiable occlusion under full range dropout is omitted from that observable
cell and retained in the raw source. Unsupported axes/ranges/combinations fail
validation. Missing cells are reported rather than filled with substituted runs.

All forty existing recording arms feed per-family scorecards. Recorded delivery,
stop, refusal, collision, timeout, infeasible and incomplete categories stay
separate. Category counts describe outcome/criterion classes; each raw row's
`passed` and `success` fields retain the actual gate and full-delivery result.
Prediction and effort-proxy denominators are separate from task outcomes.
Both arms share physical cases and are not independent episodes. Empty measured
subsets stay null. No effort proxy is presented as fuel or measured energy.

`inspection.zip` is a deterministic headless JSON inspection export, not a site
or deployment. It includes the complete report and a digest manifest, explicit
source/control/model identities and all 118 accepted measured misses. The
independent `scripts/verify-component-inspection.py` checks the saved report
against the catalogue. `scripts/run-experimental-components.py --check`
recomputes the complete bounded component result. `cost.json` records actual
wall time and output size separately from reproducible values. Human visuals
#351/#385, real calibration, learned-control qualification and publication remain
outside this evidence.
