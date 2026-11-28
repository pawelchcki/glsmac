# Original Base Operations locations

This case opens the GOG Alien Crossfire 2.0 Base Operations report from
the first Gaian city on the seeded 40×80 flat-arid map at Citizen difficulty.
It uses the actual MENU, HQ and Base Operations pointer controls, clicks the
sole Production row once, then presses Escape. Two independent Wine 11.20
runs agree at four checkpoints. The first and last checkpoints show the
gameplay map. The two report checkpoints show an unselected row and then a
selected row.

The recorder reads the original 1024×768 viewport. It measures 21 painted
rectangles at each report checkpoint, including pane outlines, tab and
footer fills, their labels, the report title, and the Production row's
outline, glyphs and two icons. Color-bounded pixels supply the rectangles.
OCR supplies the report title, tab and footer labels, city name, project,
and literal status line. The city name agrees with a separately read
native base record. The project line reads FORMERS in both report images,
and the native city records the Formers project. Status glyphs read
`(9/16) TURNS: 7` in this fixture.

| Painted element | Viewport bounds |
| --- | --- |
| Heading and tabs pane | [190, 6, 834, 54] |
| Heading inset | [193, 9, 831, 29] |
| Report title | [427, 13, 596, 24] |
| Production list pane | [190, 56, 834, 503] |
| Footer inset | [262, 507, 762, 533] |
| Production tab | [193, 31, 403, 51] |
| Citizens tab | [405, 31, 617, 51] |
| Garrison tab | [619, 31, 831, 51] |
| Datalinks button | [265, 510, 511, 530] |
| Close button | [513, 510, 759, 530] |
| Production row outline | [193, 59, 831, 99] |
| City and project icons | [196, 67, 230, 92] and [442, 70, 474, 94] |

Viewport rectangles have a top-left origin and exclusive right and bottom
edges. The native report also exposes report-local client
`[26, 3, 670, 500]`, frame `[23, 0, 673, 553]` and row focus
`[29, 56, 668, 96]` rectangles at both open checkpoints. The recorder
preserves those separately from the painted pixel locations.

The open report selects the Production tab and leaves the first row
unselected with native selection code −1. Clicking the row changes the
native code to 1024 and the outline RGB from (59, 90, 51) to (0, 235, 0).
All measured rectangles remain fixed. The report links the visible row to
Gaia's Landing at native tile (19, 67). Escape restores the gameplay map
with the Turn Complete label visible and clears the observed report elements.

The exported state matches for all seven native players, bases and units
at the four checkpoints. The recorder compares the parsed native state, including
research, production, resources, worked tiles, movement, orders, work and
damage. The [earlier report navigation trace](base-operations-contract.md)
covers opening the city panel from a double-click and returning to the
selected report. This location trace covers the main Production report
surface. Other tabs, governor controls, Base Locator, action-button effects,
multi-city selection and native hitbox alignment remain open. Raw images
and native inspection notes stay private.

[Cases](cases/base-operations-locations.json) ·
[Original observations](observations/smacx-gog-2.0-base-operations-locations.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/base-operations-locations.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/base_operations_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-base-operations-locations-raw' \
  --output /tmp/smac-base-operations-locations.json --timeout 235
python3 -m unittest discover -s tools/behavior-tests -p test_base_operations_locations_reference.py
```
