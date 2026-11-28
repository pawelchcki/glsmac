# First city production queue

One original game starts on the seed 1 synthetic flat-arid map at Citizen difficulty. The
Gaian first city Gaia’s Landing opens in MY 2101 with Formers as the active project, 9
stored minerals, and an empty waiting queue. The case uses the original Queue button, two
option cards, Insert, OK, an occupied queue row, and Delete. Escape after accepting the
deletion returns to the map in the same year. [Case
inputs](cases/production-queue-locations.json), [original
recorder](production_queue_locations_original.py), [repeat-2
observations](observations/smacx-gog-2.0-production-queue-locations.json).

| Checkpoint | Waiting native items | Painted queue focus | Native picker focus |
| --- | --- | --- | --- |
| Open Queue | Empty | Row 1 | Colony Pod |
| Select Scout Patrol | Empty | Row 1 | Scout Patrol |
| Insert Scout Patrol | Scout Patrol | Row 2 | Scout Patrol |
| Select Colony Pod | Scout Patrol | Row 2 | Colony Pod |
| Insert Colony Pod | Scout Patrol, Colony Pod | Row 3 | Colony Pod |
| Click OK | Scout Patrol, Colony Pod | None | Picker closed |
| Click row 1 | Scout Patrol, Colony Pod | Row 1 | Scout Patrol |
| Click Delete | Colony Pod | Row 1 | Scout Patrol |
| Click OK | Colony Pod | None | Picker closed |

Insert changes the waiting list while the picker is still visible and moves the blue queue
highlight to the next slot. Deleting the first occupied row shifts Colony Pod into row 1.
The blue highlight stays on that row while the option card outline stays on Scout Patrol.
The two highlights therefore represent different selections. Formers remains the active
project and mineral stock stays at 9 through the last map checkpoint. Native IDs are 1 for
Formers, 2 for Scout Patrol, and 0 for Colony Pod. The explicit queue size distinguishes a
waiting Colony Pod from trailing unused zero words.

The record stores the queue pane, button, eight numbered rows and the blue row highlight in
1024 × 768 viewport coordinates from the top-left corner. The Queue button fills `[143, 574,
238, 594]`, and row 1’s highlight fills `[148, 598, 233, 612]`. Each following row starts 14
pixels lower. The picker’s six footer controls are Help, OK, Replace, Insert, Delete, and
Cancel. Their painted extents match their native child rectangles after translation by
`(149, 65)`. The first Insert moves its native child registration from index 3 to 0 while
the painted button stays in the fourth footer position. Delete likewise moves from registry
index 4 to 0 while remaining the fifth painted button. The original option list is read
independently of the screenshot, and its focused card is verified against the white painted
outline. The original Queue estimates 8 turns for Scout Patrol and 24 turns for Colony Pod
at every open checkpoint. Each rendered row is read at three OCR scales and compared with
its native waiting item. [First-city locations](first-city-locations.md), [stock Change
Production picker](choose-production-locations.md).

The two fresh Wine runs matched at all 12 checkpoints. Each checkpoint rechecked the
observed seven factions, bases, units, and research fields, all six rival queue records, and
the Gaian active prototype table. The original executable, runtime, recorder and synthetic
map fingerprints are in the observation file. Screenshots and runtime products stay in the
private capture directory. The asset-free tests check chronology, native queue edits, row
geometry, control geometry, and consistency with earlier original records. [Evidence
tests](../test_production_queue_locations.py).

Replace and Cancel were measured as visible controls. The case exercised Insert, Delete, and
OK. Queue capacity, Help behavior, project completion and promotion, disk persistence, and
other cities or resolutions remain outside this recording.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows
helper directory. [Capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/production-queue-locations.json \
  --command 'python3 tools/behavior-tests/ui/production_queue_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-production-queue-raw' \
  --output /tmp/smac-production-queue-locations.json --timeout 260
python3 -m unittest discover -s tools/behavior-tests -p test_production_queue_locations.py
```
