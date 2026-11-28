# Original Needlejet fuel at Turn Complete

Both cases replay the [recorded first Needlejet flight](design-workshop-needlejet-flight.md)
through its eastward sortie and return to Gaia's Landing in MY2102. That
opening uses the GOG Alien Crossfire 2.0 executable, the seed-1 Citizen
Gaian air fixture with Doctrine: Air Power and Industrial Base, and the
declared mineral input on the confirmed Needlejet production project.
The refueling cases make every additional change through the original
controls after that route.

| Location when the player confirms Turn Complete | Before | After |
| --- | --- | --- |
| Gaia's Landing `(19,67)` | MY2102, green fuel `18/20`, 8 moves and 6 native movement thirds spent | MY2103, green fuel `20/20`, 10 moves and 0 movement thirds spent |
| One extra Keypad Right move to `(21,67)` | MY2102, green fuel `17/20`, 7 moves and 9 movement thirds spent | MY2102, yellow fuel `10/20`, 10 moves and 0 movement thirds spent |

Turn Complete opens an Operations Director prompt about units that have
yet to move. Cancel has focus. Down selects “Yes, end the turn.” Enter
confirms the choice and returns to the selected aircraft in both cases.
Its native runtime unit, design, owner, home base and tile stay unchanged
across the confirmation. Native turn 3 is visible at home. The away case
returns to the map at native turn 2, agrees with the displayed MY2102, and
changes the aircraft's recorded native `work` byte from 0 to 1. The trace
reads that byte without assigning it a gameplay meaning.

Gaia's Landing mineral stock rises from 0 to 1 in both cases. The traced
players and cities for all seven factions match between the two final
checkpoints. Their projected native worlds differ only in the turn counter,
aircraft position and aircraft `work` byte. Opening the confirmation and
changing focus preserve the recorded world in each case.

The [recording](observations/smacx-gog-2.0-design-workshop-needlejet-refuel.json)
captures nine checkpoints and 147 viewport measurements across the two
cases, with two independent matching runs per case. The rendered
measurements use the original 1024 × 768 viewport. They cover the
selected aircraft, tile, remaining moves, painted fuel and fuel color,
mission year, Turn Complete button, visible confirmation outline,
prompt, both choice rows and OK. Pixel bounds have an upper-left origin
and exclusive right and bottom edges. Fuel reads come from the rendered
label and numerals.

The away trace ends on the first map state after confirmation. It leaves
later action selection, fuel exhaustion, crashes, additional air turns,
and servicing at other locations open. Raw screenshots remain private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-needlejet-refuel.json \
  --command 'python3 -m ui.workshop_needlejet_refuel_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-needlejet-refuel-raw' \
  --output /tmp/smac-needlejet-refuel-observations.json --timeout 570 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_needlejet_refuel.py'
```
