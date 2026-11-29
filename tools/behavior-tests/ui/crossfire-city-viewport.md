# Original Alien Crossfire city and production queue at 800×600

Two fresh original Alien Crossfire runs on private physical 800×600
displays agree across ten checkpoints. The seeded Gaian/Citizen game
opens Gaia's Landing in MY2101. Enter opens the original Base Control
Screen and its tutorial. Close on the tutorial exposes the city, then
Resource, Support, and Psych show distinct original content. Clicking
Resource again restores its worked-tile display. The original OK
control returns to the map after the queue inspection.
[Small-display startup](crossfire-menu-viewport.md) ·
[Declared case](cases/crossfire-city-viewport.json) ·
[Original observation](observations/smacx-gog-2.0-crossfire-city-viewport.json)

## City layout

The record measures the upper governor bar and its controls, the
nutrient, commerce, mission, facilities, and resource panels, and the
three tabs. The lower city retains its production stock grid, eight
waiting queue rows, the city title and arrows, inhabitants, present
forces, and supported forces. Rename, OK, Queue, Change, and Hurry
retain measured visible controls. The chosen tabs agree with the
original city window's native selection. The native indices are Resource 0,
Support 2, and Psych 1. A support grid and city mark
replace the Resource tile view. Psych paints an **Unmodified** report
and an inhabitant portrait.

| Compact element | Measured bounds |
| --- | --- |
| Native upper city window | `[37,0,795,387]` |
| City name glyphs | `[317,424,481,442]` |
| Resource, Support, Psych | `[206,234,334,254]`, `[336,234,464,254]`, `[466,234,594,254]` |
| Base facilities pane | `[600,33,736,257]` |
| Production pane | `[8,403,137,591]` |
| Build queue pane | `[140,403,241,539]` |
| Inhabitants pane | `[265,457,536,519]` |
| Forces Supported pane | `[552,404,799,595]` |

The original 1024×768 first-city trace shows a separate allocation pane.
The compact trace samples the visible three-resource strip and its bars.
The separate Classic 800×600 record uses a different city and project,
but also shows three tabs and eight waiting queue rows.
[Alien Crossfire first city at 1024×768](first-city-locations.md) ·
[Classic city at 800×600](classic-city-viewport.md)

## Queue focus and cancellation

The original Queue button opens a five-column, three-row grid with
15 visible card slots. Five contain the same named original options
as the earlier stock 1024×768 route. The compact queue highlights
its first waiting row and initially focuses Colony Pod. A real
Left press moves the white card outline and the native picker focus
to Scout Patrol. The highlighted queue row stays fixed. Clicking the
partly covered Cancel button closes the picker and removes the
waiting-row highlight. The city returns with Formers active, nine
minerals, and no waiting projects. All seven original owners retain
their observed cities, units, production, and queues.
[Original 1024×768 queue edits](production-queue-locations.md)

All visible card frames, painted option titles and detail-line locations,
the focus outline, and the six footer controls are recorded. The Help
and Cancel label crops are partly covered by the HUD. Their native button
order and the successful original Cancel input bind those visible controls.
Coordinates use half-open bounds in the unscaled 800×600 viewport.
The location index has 463 viewport rectangles and 98 native logical
window and control rectangles.
Queue writes, city data changes, production completion, and transient
animation are outside this route. Raw screenshots remain private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with `SMAC_UI_WINDOWS_PYTHON_ROOT`, pinned Wine 11.20, and the private
audio sink dependencies from the
[compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-city-viewport.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_city_viewport_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-city-800' \
  --output /tmp/smac-city-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_city_viewport.py'
```
