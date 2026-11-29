# Original rising sea at an occupied farm and road

This follows the seeded original GOG Alien Crossfire 2.0 Gaians/Citizen
opening and the [observed sea schedule](sea-level-turn-contract.md). A
private 40×80 map declares one contour-60 land tile at (21,67) with a Farm
and Road. The original plays the Gaia's Landing Scout Patrol one tile east
using its actual keypad control. The Scout reaches the prepared shore and
uses Hold. At that checkpoint it has spent one native movement third.

Both cases receive the declared pending upward step, increment 1 and
threshold 20. Starting progress 18 leaves the schedule at 19 after one
ordinary Turn Complete. Starting progress 19 reaches 20 and applies native
sea level 0→1. Remaining actions and map inputs agree across cases.

| Original checkpoint | Below-threshold control | Rising sea |
| --- | --- | --- |
| Settled tile (21,67) | Land, contour 60 | Ocean Shelf, contour 60 |
| Farm and Road item bits | Present | Cleared |
| Scout Patrol | Stays at (21,67) on Hold | Removed from the live roster |
| Tile HUD after selection | Elev: 10m, Endangered, Flat & Arid, Farm and Road | Ocean Shelf, Depth: 37m |

At the actual original improvement write, the Farm and Road bits clear
while the Scout remains on its original land row. The subsequent vehicle
removal call takes native slot 0. Its return establishes that the scout
has left the live inventory and the tile's vehicle item bit has cleared.
The tile is still classified as land at that matched return. By the native
climate return the tile is in altitude band 2 and region 65, and the
original Chief Planetologist next presents the global sea-rise warning.
The user acknowledges its original OK control.

The full 1,600-tile census differs between settled cases only at (21,67).
The native occupancy nibble in the recorded tile row still reads 1
after the flood. The removed vehicle is independently established by the
vehicle item bit and the complete live inventory. All seven factions and
bases remain. When the original compacts the vehicle array after removal,
each of the six other vehicles retains its owner, prototype, location and
other recorded state under its new slot. The paired faction economies and
research agree.

The same original map click produces two meaningful HUD views. In the
control it selects the surviving Scout, clears native Hold code 2 to 0
and displays No Orders along with the improved land readout. After the
flood the click inspects empty water and displays its native coordinates.
The viewport snapshots include warning text and OK, the year, and the
terrain and unit glyph locations in 1024×768 pixels. Exact tile coordinates
and contour values keep their native units. Other unit kinds and
improvements remain outside this bounded case.

## Re-record

From tools/behavior-tests, use the original installation, Wine 11.20,
Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/flooded-shore.json \
  --output /tmp/flooded-shore.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.flooded_shore_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/flooded-shore-private"
python -m unittest test_flooded_shore_reference
```

Original binaries, raw event logs and frames stay private.
