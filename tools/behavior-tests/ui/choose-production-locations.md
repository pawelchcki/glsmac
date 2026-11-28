# Original first-city Choose Production locations

This case opens Gaia's Landing in the [stock seeded first city](first-city-locations.md)
and clicks Change. The original Gaian/Citizen fixture runs in
MY2101 on the 40×80 flat-arid map. Two fresh GOG Alien Crossfire 2.0
runs under Wine 11.20 agree at 11 checkpoints. The recorder checks
the parsed original state of all seven factions, bases and units, 25
active prototype definitions, and the city's Formers project and empty
production queue throughout.

The picker displays a 5×4 grid. Five top-row cards contain options and
15 other slots have painted frames. The native page starts at index 0,
with capacity 20. Its scroll control is hidden. The entire visible child
registry consists of Help, Workshop, OK and Cancel. The picker has no
visible tab or page controls in this fixture.

## Visible options and controls

Each open checkpoint measures 51 viewport rectangles: the grid and
footer outlines, 20 slot frames, a white focus outline, five labels,
five icon foregrounds, ten detail lines, and four footer buttons with
four labels. The recorder reads each option's label, ID and detail text
from the original native lists, and measures the corresponding paint
in the live image. Footer text is read independently by OCR.

| Native option ID | Label | Painted card | Native detail lines |
| --- | --- | --- | --- |
| 2 | Scout Patrol | [176, 69, 308, 174] | 0 turns · 1-1-1 |
| 0 | Colony Pod | [311, 69, 443, 174] | 15 turns · 0-1-1 |
| 1 | Formers | [446, 69, 578, 174] | 7 turns · 0-1-1 |
| 69 | Stockpile Energy | [581, 69, 713, 174] | 1 Energy per turn · Minerals to Energy |
| 72 | The Weather Paradigm | [716, 69, 848, 174] | 151 turns · Terraform Rate +50% |

Bounds use the original 1024×768 viewport, with top-left origin and
exclusive right and bottom edges. The combined grid spans
[176, 69, 848, 498]. The footer spans [303, 502, 718, 528]. Adding
(149, 65) to each native-local footer rectangle aligns its edges with
the corresponding painted fill. The observation preserves both
coordinate spaces.

## Selection and dismissal

The picker first highlights Formers on the original project. Right
moves the highlight to Stockpile Energy. Tab and Page Down leave
both the focused index and page start fixed. Clicking the Scout Patrol
card moves the highlight to that item. The native selection and the
white painted outline agree at every open checkpoint. Card frames,
title and detail glyph bounds stay fixed. The sampled icon foreground
extents for Formers and Scout Patrol differ between focused and unfocused
paint.

Clicking Cancel closes the picker, clears its native selection to −1
and restores the same measured 51-element city layout. Opening the
picker again restores Formers at index 2. Escape clears the picker
selection and returns to the city with the same measured title,
production pane and Change control. A second Escape returns to the map.
The Escape route's city checks use those three stable landmarks.
The original Formers project, minerals and prototype records are
preserved by both dismissal routes.

This case covers the basic one-page stock picker and its measured
controls. Confirming another project, Help and Workshop actions,
alternate options, actual scrolling across multiple pages, and
tooltip timing remain open. Original captures stay private.

[Cases](cases/choose-production-locations.json) ·
[Original observations](observations/smacx-gog-2.0-choose-production-locations.json)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/choose-production-locations.json \
  --command 'python3 tools/behavior-tests/ui/production_picker_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-choose-production-raw' \
  --output /tmp/smac-choose-production-locations.json --timeout 260
python3 -m unittest discover -s tools/behavior-tests -p test_choose_production_locations.py
```
