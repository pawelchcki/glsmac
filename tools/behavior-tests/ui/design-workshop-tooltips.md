# Alien Crossfire stock Workshop tooltips

Two fresh original GOG Alien Crossfire runs open the stock first-city Workshop
with a new Scout Infantry draft. The pointer sweep covers the main Workshop
screen at 1024 × 768, including all seven action buttons, six component-card
centers, fourteen advice presets, ten visible roster cells, both roster
arrows, and the draft name.

| Target | Original display |
| --- | --- |
| Apply, Retire, Done, Rename and Cancel | Each shows a separate one-line tooltip above its face. The tooltip can cover part of the neighboring control above it. |
| Obsolete and Upgrade | Each shows two text lines in a white-bordered 28-pixel frame. |
| Vehicle presets | Every preset shows the same two-line advice. Its frame follows the preset row. The right column frames end at the viewport's right edge. |
| Component-card centers, visible roster cells, arrows and draft name | No tooltip frame appears in the eight sampled images at each target. The Workshop caption stays fixed. |

The sweep uses real pointer moves. Each sampled interval begins at least
200 ms after moving and uses eight images at least 250 ms apart. Positive
observations retain the settled frame, each glyph line, any painted focus,
and the control rectangles that overlap the tooltip. This records the
sampled states and supports a bounded absence for the listed targets.
It does not resolve the precise onset or every pixel within a control.

The Cancel frame stays at `[673, 501, 781, 515]` when the pointer re-enters
18 pixels right and 3 pixels down from the button center. The trace then
moves directly from Cancel to Done and off the controls. It
also closes the Workshop with Cancel's tooltip visible and reopens to a
clear Workshop. The original draft, all seven players, prototype roster,
and city project and queue stay fixed.

For the audio check, the original Audio/Visual controls leave Main and SFX
on and turn Voice and Music off. The private virtual mixer observes one
original-game playback stream. A 2.65-second neutral window is silent,
the same window spanning entry onto Cancel contains a signal, and a
window spanning departure is silent. This covers the Cancel hover entry
under those settings. Raw audio and screenshots stay private.

Run the asset-free tests with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_tooltips.py`.

[Declared case](cases/design-workshop-tooltips.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-tooltips.json)
