# Alien Crossfire Workshop exit on a new Laser Squad draft

Two isolated original GOG Alien Crossfire runs start at MY2101 with the same
seeded arid map and private Applied Physics starting-tech replacement as the
[Workshop Apply trace](design-workshop-creation.md). The capture
compares the complete current seven-player state and active prototype table
to that earlier fixture before either branch.

The player opens the Workshop and selects Laser in the Weapon picker for each
branch. Both times the original paints Laser Squad at 16 minerals in new slot
1, with no committed row at native slot 64. Neither sequence clicks Apply.

| Original control | Immediate result | Gaia's Landing production |
| --- | --- | --- |
| Cancel | The Workshop closes and the active design table stays unchanged. | The current Colony Pod project stays selected, and Laser Squad is absent. |
| Done | The Workshop closes and allocates Laser Squad at native slot 64. Its active row stores the infantry chassis, Laser weapon, no armor, Fission reactor, no special abilities, and an incomplete prototype. | The chooser offers Laser Squad at three turns with stats 2-1-1. The trace focuses the new offer and cancels the chooser. Colony Pod, 13 stored minerals, and the empty waiting queue remain intact. |

Reopening the Workshop after Done shows the next empty slot. Selecting Laser
Squad from the visible roster reopens the committed design. All player units,
base fields, and research remain stable throughout the sequence.

The trace measures the final Workshop controls and draft labels, Weapon and
production cells, selected outlines, first-city controls, and active project.
Bounds are half-open rectangles in the original 1024 × 768 viewport. This
case ends before building the design or advancing a turn. Original screenshots
and the private faction file remain local.

Run the checks without original assets with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_done_cancel.py`.

[Declared case](cases/design-workshop-done-cancel.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-done-cancel.json)
