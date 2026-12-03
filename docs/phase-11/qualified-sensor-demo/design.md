# Qualified sensor inspection view

Retain the existing executed-loader scene and right-hand instrument rail. The
amber predicted pose is the single visual emphasis; the actual material surface
always comes from executed physics. Forecast status and received errors sit next
to the existing sensor/control state, with source hashes in the disclosure.

Palette reuses the current tokens: ground #050a0c, ink #eeeae0, muted #a4ada9,
rule #34403f, ore #d6aa6b and sample #9cd6bc. Reuse the bundled Space Grotesk type
system and tabular numeric readouts. Add no assets, fonts or dependencies.

    header: Kessel / recorded sensor forecast / evidence
    executed scene + optional amber pose | left-aligned instrument rail
    request-driven playback             | status, errors, settings, source

Keep the scene as the opening subject. Avoid extra cards, animation and decorative
stats. Separate per-run inference from immediate overlay visibility. Show the
input-gate decision and the measured result as different facts; a measured miss
must remain visible. The score is a ranking, never a confidence percentage.

Review: retain the established scene, colours and type instead of creating a new
dashboard. Make partial horizons, missing range and unsupported control contexts
clear without presenting them as deliveries or accepted forecasts. Preserve focus,
keyboard operation, responsive layout and reduced-motion behaviour. Pure tests
cover presentation states and source gates; browser/screenshots remain excluded
by the standing user instruction. Human visual acceptance remains open.
