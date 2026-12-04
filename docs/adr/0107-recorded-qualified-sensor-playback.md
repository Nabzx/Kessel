# ADR-0107: Play verified sensor recordings without the simulator

Status: Accepted within the maintainer's continuing request to work through the
demo with bounded repository work, regular commits, pushes and checked merges.

Add a separate static recorded-synthetic viewer using all forty complete traces
already reviewed under ADR-0106. Do not run new inference, physics, training,
browser automation or a service. Do not change frozen numerical sources, evidence,
the main walkthrough, runtime behaviour or open human visual reviews.

Prepare a deterministic catalogue and forty byte-identical gzip members from the
existing verified capsule. Validate each through the offline checker before
export. Include both forecast toggles for all twenty cases, original member/input
hashes, case/source/pattern/seed, reviewed outcome/counts and receipt references.
Keep aggregate trace/catalogue size below 8 MiB, each compressed/decoded trace
below 16 MiB and each trace below 1,001 frames. Reproduction and a read-only package
check run in CI. This is a static repository artefact, not a publication or release.

Use existing local assets and the executed loader/material scene. Keep the amber
accepted forecast pose and measured-error panel. Label the experience permanently
as recorded synthetic playback. No model or controller executes in the viewer.
Always show the selected recording's controller and forecast source. Preserve
partial comparisons, withheld forecasts, measured misses and separate stop/hold
outcomes. Never construct predicted global material geometry.

Offer twenty scenario recordings and their off/on pair, play/pause, one-decision
advance, seek and explicit playback pace. Start paused, honour reduced motion and
pause on selection, seek, hidden document or download. Stop at the final recorded
frame without automatically looping or selecting another case. Display only exact
recorded frames: no invented intermediate physics, commands or numeric readouts.
At displayed frame i, use the executed state at i and the issued forecast and
commands from decision i-1. Frame zero has no issued forecast or applied command.

Verify catalogue shape, local trace paths, compressed byte length and SHA-256
before bounded decompression. Validate trace identity, shapes, clocks, action and
state continuity, forecast/error provenance and accepted-ghost eligibility before
display. Require HTTPS or localhost Web Crypto; failures clear prior recording
and stop playback instead of silently reverting to illustrative data. Ignore stale
selection responses. Download original verified gzip bytes, preserving the exact
saved-member identity recognised by the offline checker. Do not admit arbitrary
uploads or claim that browser hashes authenticate a field recording.

Pure JavaScript tests cover all forty traces, integrity failures, terminal/partial
frames, held-out measured misses, race cancellation, pause/seek/pace and frame-zero
semantics. Verify static dependencies, markup bindings, source labels and syntax
without opening browser tabs. Human visuals, GPU performance and publication
remain unreviewed; #351/#385 stay open.
