# Recorded sensor playback

The isolated recorded viewer plays all forty verified sensor-runtime traces using
static files. It needs no Python simulator or model weights. It executes no new
controller actions, forecasts or physics. The main walkthrough and the separate
live simulator retain their existing behaviour.

On a repository-root static server, open:

    /docs/phase-11/recorded-sensor-demo/

HTTPS or localhost is required for Web Crypto integrity checks. Open the page
through a static server rather than `file://`. All rendering code, fonts, machine
assets and traces are local repository files. No service or browser was started
while implementing or verifying this view. Hosting and publication remain separate.

Choose one of twenty cases and its forecast-computed/disabled recording. Both
arms are present for every case; selection does not rerun inference. The cases
include every recorded family, reference control, prepared no-progress hold and
all five nominal input patterns. Recorded regression seeds outside the interactive
practice range remain recorded cases only.

Playback starts paused, with no recurring animation callbacks until Play is requested. Play, pause, advance one decision, seek with the timeline
or choose 0.5x/1x/2x/4x pace. Selection, seeking, document hiding and downloading
pause playback. The final recorded frame stops without looping or selecting
another case. Replay is explicit. Switching the forecast arm preserves the exact decision while a different scenario starts at zero. Inspect a moment jumps to saved pickup, delivery, guard, forecast-miss/withheld or final-outcome facts and pauses there. Events are derived from the trace, never authored successes. Native controls preserve keyboard operation;
reduced-motion changes pause playback and there is no automatic opening motion.

Use Link to this decision beside the timeline to open or copy the displayed
recording and decision. The link also preserves pace and forecast-pose visibility.
It always opens paused, including a link to the final frame. It uses ordinary
browser navigation and copy-link commands, with no clipboard prompt or automatic
address-bar updates. The link is hidden while data is unavailable or graphics fail.

For example, on the same static server:

    /docs/phase-11/recorded-sensor-demo/?recording=00-on&decision=7&pace=2&forecast=hide

This selects decision 7 of the nominal forecast-on recording, with 2x pace ready
for explicit playback and the forecast pose hidden. Query IDs are catalogue IDs,
never file paths. Duplicate/malformed known parameters, unknown IDs and decisions
outside that recording show an error without displaying a substitute. Choose a
recording or use Retry recording to recover explicitly. A failed valid download
retries at the same requested decision. Links without parameters keep the existing
defaults. Unrelated query data, credentials and fragments are omitted from new
share links. There is no autoplay parameter. See
[ADR-0108](../adr/0108-recorded-decision-links.md).

If 3D graphics cannot start, the viewer shows an error and a reload control rather
than leaving a broken page. If the graphics context is lost, playback stops,
pending recording loads are cancelled, prior readouts are cleared and the animation
loop stops. Late responses cannot restore stale data. Recovery requires choosing
Reload viewer; the page never reloads itself or resumes playback automatically.

Manifest, catalogue and trace reads have 15-second deadlines as well as byte caps. Selection changes cancel stream decoding. Catalogue, numeric flag and accounting checks reject malformed inputs before display. During continuous playback, changing status regions are quiet; paused/step/outcome inspection restores announcements. Human assistive-technology acceptance remains separate.

## What the scene shows

The solid loader and material surface use the exact saved physical state. There
is no generated intermediate physics or interpolated numeric readout. At displayed
frame i, the command and forecast panels use decision i-1, whose prediction was
compared with the received observation at i. Frame zero has no issued forecast or
applied command. Material geometry always uses the executed state, never a
predicted global pile. The loader and material surfaces remain visual proxies
in an uncalibrated reference simulator.

The optional amber pose uses the saved forecast only when it was available,
accepted, in scope and compared over the complete 0.1-second interval. Measured
misses remain visible even for accepted forecasts. Missing range, disabled
computation, unsupported contexts, score refusal and shortened terminal intervals
retain their own status. Stop/hold outcomes remain separate from delivered jobs.
The empirical score is not a confidence percentage.

The header and footer permanently identify recorded synthetic playback. The
source panel distinguishes fitted feedback with conventional planning from
reference control. None of these results establishes field safety, a deployed
machine product, a new qualification cohort or control benefit.

Collapsed Recording results, Observed input history and Local range comparison sections retain explicit denominators, at most six past/current observation/action inputs, and masked 5 by 5 received-target cells. Missing cells stay missing rather than becoming zero height. Input history excludes future targets and privileged state. The range table inspects saved output and received targets; it never constructs a global predicted mine/pile.

## Portable preview

Create a deterministic static preview inside the repository:

    python3 scripts/package-recorded-sensor-demo.py --output .local/my-recorded-preview
    python3 scripts/verify-recorded-sensor-package.py .local/my-recorded-preview.zip

Choose an unused output path under `.local`. The preview contains original recording bytes, required local code/assets/notices, narrow visual configuration and a scope note. It excludes training tools, weights and private files. The exporter caps content at 32 MiB and 256 files; the independent verifier checks hashes, archive paths, dependency closure and exact source copies without extracting untrusted paths or starting a service. Serve the preview directory manually with a static server when desired. Creating it is not hosting or publication. No server/browser is started by either command.

## Integrity and original-byte downloads

A deterministic catalogue lists both arms of all twenty cases, reviewed counts
and outcomes, checkpoint/receipt references, original member names and SHA-256.
Before displaying a trace the adapter checks the catalogue against the manifest,
local trace path, compressed byte count and SHA-256, then decompresses within
16 MiB and checks the observation/control/state/error contract. Data size is
5,476,157 bytes, below the 8 MiB cap. Each recording has at most 1,001 frames.

A failed or stale selection cannot display a previous recording as the new one.
Failures clear prior recording data and stop playback; there is no illustrative
fallback. The catalogue contains known saved members only; arbitrary uploads are
not accepted. Browser hashes check package consistency, not field authenticity.

Download pauses playback and saves the original gzip bytes, with the same exact
member identity recognised by [the offline checker](qualified-sensor-trace-review.md):

    python3 scripts/review-qualified-sensor-trace.py --trace .local/kessel-recorded-00-on.json.gz

The download location depends on browser settings. Move the file inside the repo
before invoking that checker. It should identify `00-on.json.gz` as an exact
verified capsule member. Reformatting or recompressing removes exact byte identity.

## Reproduction and validation

The preparer independently verifies the existing numerical/model receipts and
reviews each source trace before copying it. It never extracts paths from trace
metadata, modifies frozen evidence or calls a model/physical kernel.

    python3 scripts/prepare-recorded-sensor-demo.py --check
    node --check docs/phase-11/recorded-sensor-demo/viewer.js
    node --test scripts/tests/recorded-sensor.test.mjs scripts/tests/recorded-sensor-*.test.mjs

`--check` is read-only. To reproduce the data copies intentionally, use `--write`;
this writes only the fixed catalogue, manifest and forty trace paths in the
recorded viewer directory. The manifest binds the preparer, reviewer, ADR-0107,
original source archive and runtime receipt. It excludes the presentation sources,
which have separate syntax, dependency and pure-client tests.

Tests check all forty recordings, exact forecast/command-to-frame alignment,
accepted measured misses, withheld terminal comparisons, separate hold outcomes,
control equality across toggles, pause/seek/pace, stale responses, original-byte
downloads, bad integrity, bounded decompression, markup and local dependencies.
The startup regression harness executes the actual viewer entry point with
in-process DOM and graphics stubs. It covers renderer-construction failure,
context loss during playback/catalogue/trace loading, cancellation, late responses
and explicit reload recovery. It creates no real DOM, browser or graphics context
and does not establish rendering or GPU compatibility.
Link tests cover all forty recordings' initial/middle/final bounds, settings,
malformed/ambiguous parameters, exact paused restoration, terminal replay, explicit
invalid-link recovery, download retry and stale responses.
No browser, screenshot, GPU or human visual acceptance is claimed. Visual reviews
#351/#385 and publication remain open. See
[ADR-0107](../adr/0107-recorded-qualified-sensor-playback.md).

The twenty-ticket engineering batch, exact issue/commit/merge references and retained limitations are tracked in [the batch record](recorded-demo-engineering-batch.md).
