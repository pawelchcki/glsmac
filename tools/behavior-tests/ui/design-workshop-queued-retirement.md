# Original Workshop Retire with a populated production queue

This case replays the [natural first Laser Squad build](design-workshop-first-production.md)
in the GOG Alien Crossfire 2.0 executable. Laser Squad occupies active
design slot 64 and has one built unit in Gaia's Landing at MY2104.
The player uses the original queue editor to add another Laser Squad,
Scout Patrol and Colony Pod while the city keeps Laser Squad as its
current project.

| Original controls | Observed result |
| --- | --- |
| Open the city and Queue | The city starts on Laser Squad with an empty waiting queue. The editor shows four available production offers. The white option focus starts on Colony Pod and the waiting highlight starts at row 1. |
| Select and Insert Laser Squad, Scout Patrol, then Colony Pod | Each Insert appends to the waiting rows and advances the waiting highlight to the next empty row. The option focus stays with the selected card. After OK, waiting IDs are `[64, 2, 0]`, and the current project is still 64. |
| Workshop Retire, Down, Enter | The warning names one unit to be disbanded. Confirming removes that unit and active design slot 64, removes the waiting Laser Squad entry, and keeps Scout Patrol then Colony Pod in waiting order. Gaia's Landing switches its current project to Stockpile Energy, native ID `-69`. |
| Done and click Gaia's Landing on the map | The city reopens in MY2104. The painted current project reads Stockpile Energy, with Scout Patrol and Colony Pod in waiting rows 1 and 2. |
| Reopen Queue, then Cancel | The queue editor shows Scout Patrol, Colony Pod and Stockpile Energy. The waiting highlight is on empty row 3. Cancel preserves both waiting rows and the current project. |

Gaia's Landing has zero mineral stock throughout. All seven treasuries
and the six rival queues keep their recorded values. The all-player
world projection changes only when retirement removes the built unit and
replaces Gaia's Landing's active project.

The [recording](observations/smacx-gog-2.0-design-workshop-queued-retirement.json)
contains 21 checkpoints and 608 viewport measurements in each of two
independent matching original runs. The queue editor measurements include
all 20 visible card frames, their occupied labels, both focus states, all
six footer controls and the eight visible waiting rows. The footer bounds
match the live native widget rectangles. The trace also measures the
Workshop Retire control, warning/options and the map's project label.
Measurements use the unscaled 1024 × 768 viewport, with an upper-left
origin and exclusive right and bottom edges. Raw screenshots stay private.

The trace ends in the same turn. It covers one city and one waiting
entry of the retired design. Longer queues, multiple cities, repeated
matching waiting entries and later production remain untested.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-queued-retirement.json \
  --command 'python3 -m ui.workshop_queued_retirement_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-queued-retire-raw' \
  --output /tmp/smac-queued-retire-observations.json --timeout 465 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_queued_retirement.py'
```
