# Original Alien Crossfire queue edits at 800×600

Two fresh original Alien Crossfire runs on private physical 800×600
displays match at 18 checkpoints. Both open the seeded Gaian first
city in MY2101 with Formers active, nine stored minerals, and an
empty waiting queue. The original city tutorial, stock queue controls,
and five available projects match the earlier compact city route.
[Compact city baseline](crossfire-city-viewport.md) ·
[Declared case](cases/crossfire-city-queue.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-city-queue.json)

## Insert, Delete, and Cancel

The original Queue button starts on Colony Pod with empty slot 1
highlighted. Left focuses Scout Patrol. Insert writes Scout Patrol to
the native waiting list while the picker stays open. The painted queue
highlight moves to empty slot 2. Cancel closes the picker and restores
the empty list. Reopening confirms the removal of the draft.

The recorder repeats Insert and clicks OK. Scout Patrol remains in
slot 1. Clicking that occupied row opens the picker with Scout Patrol
focused. Delete immediately empties the native list with slot 1 still
highlighted. Cancel restores Scout Patrol. Reopening, deleting, and
clicking OK leaves the queue empty. The city closes back to the map
in the same year.

## Governor state

The first Insert disables the native Governor at the Gaian city, while
the picker is still open. The original per-base flag word changes from
`0xC0DFBE41` to `0x00DFBE41`. Cancel restores the waiting list and
leaves the Governor's active bit clear. At that checkpoint the visible
Governor button still paints selected. After the later OK the button
paints unselected, and the final map caption reads **(Formers)** in place
of **(Gov: Formers)**. The native permission to manage production stays
set through the route.

The active Formers project, nine minerals, and the observed world of
all seven players stay fixed. The other six cities retain their projects,
waiting lists, and Governor flags. The trace records no completed
production, turn advance, disk persistence, or later Governor behavior.

## Measured controls

| Original element | Measured viewport bounds |
| --- | --- |
| Waiting slot 1 highlight | `[148,433,233,445]` |
| Waiting slot 2 highlight | `[148,445,233,457]` |
| Occupied Scout Patrol glyphs | `[149,436,218,443]` |
| Governor face | `[318,8,482,26]` |
| Initial map production caption | `[393,249,473,260]` |
| Final map production caption | `[407,249,460,260]` |

The picker records its 5×3 grid, every card and footer control,
native card index, and painted focus outline. The native registration
index of Insert and Delete moves to 0 when clicked, while its painted
button position stays fixed. The first and last footer labels share
the lower HUD edge. The actual Cancel click and original button
registrations identify those controls. The waiting row and card focus
are recorded separately. Bounds use a top-left origin and exclude
right and bottom edges. The location index has 669 viewport rectangles
and 60 native logical rectangles. Screenshots and any original sound
stay private.
[Original queue behavior at 1024×768](production-queue-locations.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with `SMAC_UI_WINDOWS_PYTHON_ROOT`, pinned Wine 11.20, and the private
audio dependencies from the
[compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-city-queue.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_city_queue_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-city-queue-800' \
  --output /tmp/smac-city-queue-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_city_queue.py'
```
