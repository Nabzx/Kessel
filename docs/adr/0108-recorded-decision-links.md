# ADR-0108: Link to an exact recorded decision

Status: Accepted within the maintainer's continuing request for bounded repository
work with regular commits, pushes and checked merges.

Add optional query parameters to the isolated ADR-0107 recorded viewer: recording
ID, exact decision index, playback pace and forecast-pose visibility. Resolve IDs
only through the existing verified catalogue. Reject duplicate or malformed known
parameters, unknown recording IDs and decisions outside the selected recording.
Do not clamp to another decision or load a user-provided path. Ignore unrelated
query parameters when reading a link and omit them when creating a share link.

After loading and validating the selected recording, restore its exact decision,
pace and visibility while remaining paused. Default links without these parameters
retain nominal forecast-on, decision zero, 1x pace and visible accepted poses.
No autoplay parameter exists. Invalid links show an error and let the user choose
or retry a recording explicitly; do not silently show another case as the target.
Retrying a valid failed download retains its requested decision. Stale responses
and graphics failure must not restore an old link or restart playback.

Add one native Link to this decision anchor beside the existing playback controls.
It points to the displayed recording/decision/settings, with credentials, unrelated
query data and fragments removed. Use the actual viewer URL, not the document base
URL. Hide it until a verified recording is displayed. Activating it follows normal
browser navigation and opens that exact view paused; browser copy-link commands
provide sharing without clipboard permission, external services or automatic URL
rewrites. Never add automatic navigation, browser tabs, reload or publication.

Reuse the current layout, colours, typography and source labels. Add no assets,
dependencies or generated samples. Preserve all frozen numerical sources, data
copies, manifests, earlier failures and human visual reviews #351/#385. Verify all
forty decision bounds, link round trips, malformed input, failed-load retry,
stale selection, graphics cancellation and actual viewer restoration using pure
JavaScript and the existing in-process entry-point harness. Start no browser,
GPU, model, physics, socket or service.
