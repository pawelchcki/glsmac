# Original coastal Transport production and launch

The original GOG Alien Crossfire 2.0 game reuses the
[coastal Foil fixture](design-workshop-coastal-foil.md), with Gaian
starting Ecology, Doctrine: Flexibility and Industrial Base. The native
shore reader verifies Gaia's Landing at `(19,67)` and the eastward Ocean
Shelf at `(21,67)`, contour 50 in region 65.

| Checkpoint | Observed result |
| --- | --- |
| Workshop Apply | The original creates the Foil Transport from Troop Transport and Synthmetal Armor. Active slot 68 has raw cost 4 and a set prototyped flag. Its visible quote is 32 minerals. |
| Change production, highlight Transport | The native picker changes focus from Formers at list index 7 to Transport at index 3. The white outline follows the selection. The Transport cell shows 23 turns and `0-2-3`. The active project stays Formers while the picker is open. |
| Picker OK | Gaia's Landing sets current project 68 with its natural stock of 9 minerals and an empty queue. The base panel also shows 23 turns. |
| Hold and stock input | The Scout is put on Hold. The declared input then sets the confirmed project stock from 9 to 31 and verifies readback. That stock is the sole difference in the adjacent all-player world snapshots. |
| Turn Complete into MY2102 | The original builds Transport as runtime unit 7, owner 1, design 68, home base 0, at the base tile `(19,67)`. The city holds both Scout 0 and Transport 7. Project 68 remains active and mineral stock falls to zero. The original returns to the map and displays the build notice. |
| Keypad Right | The same selected Transport moves to `(21,67)` and spends three native movement thirds. It keeps home base 0 and the Scout remains the only unit at the city tile. Native water occupancy and the painted hull and flag verify the launched unit's position. The HUD reports Ocean Shelf, 488 m depth, two moves remaining, and Cargo 0/2. |

The [recording](observations/smacx-gog-2.0-design-workshop-naval-launch.json)
contains 17 checkpoints and 145 measurements in each of two independently
matching original runs. “Garrison” here means friendly units physically at
the native city tile. The trace records home assignment separately. The
observer reads the world for all seven factions and verifies the actual
one-tile movement changes only the recorded Transport position and movement
fields in that projection.

Rendered measurements use unscaled 1024 × 768 viewport pixels with an
upper-left origin and exclusive right and bottom edges. They include the
production-picker offer and focus, base and project text, the city name on
the world map, HUD and build notice, and the launched flag and hull. The
modeled hull rectangle uses the documented group of observed hull colors.
The native tile coordinates and map camera fields are recorded separately.
Raw original screenshots stay private.

Natural mineral accumulation for the design, repeat builds, loading and
unloading cargo, later naval actions, and other shoreline profiles remain
outside this case.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-naval-launch.json \
  --command 'python3 -m ui.workshop_naval_launch_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-naval-launch-raw' \
  --output /tmp/smac-naval-launch-observations.json --timeout 370 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_naval_launch.py'
```
