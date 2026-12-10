# ADR-0114: Withhold empty-target height errors in study inspection

Status: Accepted reporting correction. Preserve both executed studies, all
weights, sources, thresholds, raw receipts and failed gates without a new run.

The frozen `world_study.numeric_error` diagnostic helper divides a masked height
sum by at least one, so an empty target mask emits a zero placeholder. Its high
error rule explicitly ignores that height term when no cell is valid; the model
loss also excludes missing cells. Validation contains no empty targets. Model
fitting, validation threshold selection, all accepted/refused decisions and the
failed final qualification therefore remain unchanged.

A received height error with no target cells is unavailable, not zero. Add a
read-only derived inspection that reconstructs target masks from original source
frames, records valid-cell counts and replaces only those unmeasured height
placeholders with null. Apply the same rule to complete new learning-case forecast
comparisons. Short terminal intervals remain entirely unmeasured. Retain raw
high-error classifications and preserve every model/control outcome and miss.

Bind corrected views to the original report/trace hashes. Verify their arithmetic
without neural calls or physics, and label the original placeholders deprecated.
Future callers use the existing mask-aware scorer or the corrected vector helper;
the frozen helper remains for historical source/receipt integrity only. No
additional training, final-case reuse, gate relaxation or new admission follows.
