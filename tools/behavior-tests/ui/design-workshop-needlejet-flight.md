# Original Needlejet production and first flight

The original GOG Alien Crossfire 2.0 game reuses the
[Needlejet Workshop fixture](design-workshop-needlejet.md) with the
Gaians on Citizen, seed 1 and a flat 40 × 80 arid map. The private faction
source adds Doctrine: Air Power and Industrial Base, verified in the
original along with the original Gaian starting Ecology. Gaia's Landing
is at tile `(19,67)`.

| Checkpoint | Observed result |
| --- | --- |
| Workshop Apply | Selecting High Morale for the displayed Needlejet and applying creates Trained Gun Needlejet, active slot 65. The row has Needlejet chassis 5, weapon 0, armor 0, Fission 1, ability flags 16384, stored cost 3 and the prototyped flag. The visible cost is 24 minerals. |
| Change production | Native focus changes from Formers at list index 4 to the authored design at index 1, and the painted outline follows. The offer displays 15 turns and `1-1-10`. The current project remains Formers until picker OK. |
| Confirm and prepare the turn | Picker OK sets project 65 with its natural stock of 9 minerals and an empty queue. The base estimates 15 turns. After the Scout goes on Hold, the declared input sets only mineral stock from 9 to 23 and verifies readback on the confirmed project. |
| Turn Complete into MY2102 | The game builds runtime unit 7 for owner 1, design 65, home base 0, and places it at `(19,67)` alongside Scout 0. Project 65 remains active with stock 0. The original opens the first-air-unit milestone. |
| Back, then Close | The original opens the milestone gallery, then returns to the map with the built Needlejet selected. The map shows the construction notice. Visible fuel is `20/20` with 10 moves. |
| Keypad Right | The same selected aircraft moves east to `(21,67)` and spends three native movement thirds. The HUD shows `19/20` fuel and 9 moves. The east tile gains a unit and the Scout stays at the base. |
| Keypad Left | The aircraft returns to `(19,67)` with six movement thirds spent and home base 0. The HUD shows `18/20` fuel, 8 moves and No Orders while the aircraft stays selected. The east tile loses its occupant and both friendly units share the city tile again. |

The [recording](observations/smacx-gog-2.0-design-workshop-needlejet-flight.json)
contains 20 checkpoints and 150 viewport measurements in each of two
independent matching original runs. The world snapshot records all seven
players. The fixture write changes only the observed city mineral stock.
Across the two flight inputs, only the aircraft's position and movement
spent change in the recorded native world projection. “Garrison” means
friendly units at the city tile. The trace records home assignment separately.

Rendered measurements use original 1024 × 768 viewport pixels with an
upper-left origin and exclusive right and bottom edges. They include the
design and ability state, production offer and focus, milestone caption
and Back and Close controls, the painted Gaia's Landing map label, and the
selected-unit HUD. Fuel is read from the painted characters. The scope ends on returning to the base in
the same turn. Natural mineral accumulation for this design, end-of-turn
refueling, fuel exhaustion and other aviation actions remain untested.
Raw original screenshots stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-needlejet-flight.json \
  --command 'python3 -m ui.workshop_needlejet_flight_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-needlejet-flight-raw' \
  --output /tmp/smac-needlejet-flight-observations.json --timeout 375 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_needlejet_flight.py'
```
