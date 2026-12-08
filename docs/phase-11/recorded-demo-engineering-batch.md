# Recorded-demo engineering batch

Twenty bounded implementation tickets requested by the maintainer. Scope and limits are fixed in [ADR-0109](../adr/0109-bounded-recorded-demo-engineering-batch.md). Existing human visual reviews and publication remain open.

Implementation umbrella: [#484](https://github.com/Nabzx/Kessel/issues/484), under the Phase 11 map.

## Work list

1. [#478](https://github.com/Nabzx/Kessel/issues/478) **Stop the recorded viewer animation loop while paused** (demand-loop).

Schedule animation frames only during requested playback. Cancel on pause, seek, hidden document, selection, download and graphics failure. Resume with one clock and no elapsed-time catch-up. Verify the real entry point without a browser.

2. [#479](https://github.com/Nabzx/Kessel/issues/479) **Avoid rebuilding the recorded scene for unchanged decisions** (frame-cache).

Cache the displayed recording/decision identity. Pose visibility, pace and disclosure changes must not rebuild the solid loader or material geometry. New decisions and recording changes must update them exactly once.

3. [#480](https://github.com/Nabzx/Kessel/issues/480) **Reuse recorded material geometry buffers without changing volume** (surface-buffers).

Keep pile and receiver BufferGeometry/attributes across decisions. Update their values and normals in place. Preserve physical cell volumes, holes, bounds and zero-volume visibility against the existing height-field output using pure geometry tests.

4. [#481](https://github.com/Nabzx/Kessel/issues/481) **Handle recorded-viewer rendering failures after startup** (render-errors).

Catch rendering exceptions during play, seek and resize. Stop playback and pending loads, clear stale readouts and links, and offer explicit recovery without recursive errors or automatic reload.

5. [#482](https://github.com/Nabzx/Kessel/issues/482) **Release recorded-viewer resources when the page leaves** (teardown).

On pagehide cancel animation and requests, invalidate late responses and dispose owned geometry, materials, textures and renderer once. Never resume on a restored stale page. Use in-process resource spies, not a GPU.

6. [#483](https://github.com/Nabzx/Kessel/issues/483) **Bound recorded catalogue and trace read deadlines** (read-deadlines).

Apply a finite deadline to manifest, catalogue and compressed-trace reads. Compose user cancellation, clean up timers/readers and keep timeout failures explicit and retryable. Test with controlled promises and timers, never a real service.

7. [#485](https://github.com/Nabzx/Kessel/issues/485) **Cancel recorded gzip decoding when selection is replaced** (decode-cancel).

Observe cancellation during bounded decompression and stop reading/release the reader immediately. Keep the compressed and decoded caps and discard late results. Test cancellation and malformed streams without network or browser work.

8. [#486](https://github.com/Nabzx/Kessel/issues/486) **Tighten recorded manifest and catalogue input contracts** (catalogue-contract).

Require bounded primitive types, exact supported provenance, complete unique local trace paths, finite integer counts and valid matched pairs. Reject malformed collections, contradictory counts and unsafe metadata before trace display. Preserve all forty valid recordings.

9. [#487](https://github.com/Nabzx/Kessel/issues/487) **Match browser recording checks to the offline numeric contract** (trace-contract).

Reject nonboolean raw freshness, invalid indices/phases/actions, inconsistent final actions, source bounds and forecast metadata. Check both accepted and refused paths. Validate all forty unchanged recordings and retain measured misses and partial comparisons.

10. [#488](https://github.com/Nabzx/Kessel/issues/488) **Keep recorded playback announcements usable for assistive technology** (accessible-status).

Prevent continuous playback from flooding live regions. Restore useful paused/step/outcome announcements, keep focus stable and correctly disable unavailable controls. Verify DOM state transitions in the entry-point harness; retain manual accessibility acceptance separately.

11. [#489](https://github.com/Nabzx/Kessel/issues/489) **Identify recorded controller and forecast status consistently** (recorded-copy).

Use past/recorded wording in the static viewer and show correct fitted versus reference-controller command descriptions. Frame zero must not imply new inference. Preserve source distinctions, refusals, accepted misses and stop outcomes without changing shared live-view presentation.

12. [#490](https://github.com/Nabzx/Kessel/issues/490) **Index useful inspection moments from recorded trace facts** (event-index).

Derive initial/final, first material pickup/delivery, guard takeover/recovery, accepted measured miss and withheld/partial forecast moments from actual saved fields. Return exact display indices and do not invent events. Validate all forty traces.

13. [#491](https://github.com/Nabzx/Kessel/issues/491) **Jump to recorded inspection moments while paused** (event-jump).

Add a native, keyboard-accessible moment selector using the derived event index. Pause and seek to the exact saved frame, update readouts and decision link, clear on selection failure, and retain all cases rather than choosing only successful examples.

14. [#492](https://github.com/Nabzx/Kessel/issues/492) **Keep the same decision when comparing forecast recording arms** (paired-position).

Switch computed/disabled arms at the same recorded decision and pace while paused. A different scenario starts at zero. Validate pair identities/bounds, handle stale loads and retry, and never imply forecasts changed control.

15. [#493](https://github.com/Nabzx/Kessel/issues/493) **Show per-recording forecast coverage and measured-error counts** (recorded-summary).

Add a restrained disclosure for available, accepted, complete, high-error and shortened comparisons with explicit denominators. Distinguish unavailable forecasts and stop/hold outcomes. Use verified catalogue/trace values only, with no percentage labelled confidence or control benefit.

16. [#494](https://github.com/Nabzx/Kessel/issues/494) **Inspect the recorded causal sensor and action history** (input-history).

Add an optional read-only history disclosure using at most six consecutive recorded observation/action inputs for the displayed forecast. Show input clocks, load/speed/range health and normalised actions. Exclude future targets and privileged physical state from this input view.

17. [#495](https://github.com/Nabzx/Kessel/issues/495) **Inspect recorded local-height predictions against received range** (local-range).

Add a read-only 5 by 5 local-cell comparison for complete available forecasts. Preserve target masks, distinguish missing cells from zero height, and withhold partial/missing comparisons. Do not render an invented global predicted pile.

18. [#496](https://github.com/Nabzx/Kessel/issues/496) **Package the recorded sensor viewer as a bounded static preview** (portable-export).

Produce a deterministic repository-local preview directory/ZIP with the verified recordings and only required local rendering dependencies, assets and notices. Preserve exact recording bytes and decision links, exclude weights/private files, cap output, and start no server or browser.

19. [#497](https://github.com/Nabzx/Kessel/issues/497) **Verify recorded-preview portability and file boundaries** (portable-verify).

Independently verify archive paths, hashes, asset/dependency closure, source labels, notices, bounds and absence of private or training files. Exercise tampered/missing/path-escape cases with local files only. Add CI checks without publishing an artefact externally.

20. [#498](https://github.com/Nabzx/Kessel/issues/498) **Verify and document the twenty-ticket recorded-demo engineering batch** (batch-acceptance).

Run headless user journeys across all forty cases and relevant failures, covering paused defaults, event inspection, paired toggles, sharing, downloads and lifecycle boundaries. Document current static/live entry points, portable use, results and limitations. Keep human visuals, native GPU, field and publication work open.

## Verification and completion

The first fifteen tickets are merged and closed through PRs #499, #500 and #501. The final five are implemented and awaiting their checked merge. Exact issue/status/commit references are retained in [the batch ledger](recorded-demo-engineering-batch.json).

Local verification passes 83 JavaScript tests and 22 Python script tests. The entry-point harness exercises all forty cases through inspection, aligned comparison, sharing, exact-byte download, terminal pause and page cleanup. It uses in-process DOM/graphics stubs, not a browser or GPU. Geometry tests use CPU-side buffers against the original volume-preserving height field.

The portable preview reproduces byte-for-byte and passes independent dependency, exact-recording, hash, private-file, path and size checks. Package metrics are retained in [the verification report](recorded-demo-engineering-verification.json). No training, model inference, physical experiment, browser/GPU run, service or publication was added. Native accessibility/rendering, human visual reviews #351/#385, field validation and publication remain open.
