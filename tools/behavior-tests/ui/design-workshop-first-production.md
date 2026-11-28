# Original Workshop first production trace

This case starts from the [Applied Physics Gaian fixture](design-workshop-creation.md).
It uses the same synthetic map and seed. The base keeps its natural initial
mineral store, and all actions after setup use the original game's controls.

| Checkpoint | Observation |
| --- | --- |
| Workshop Apply | Slot 64 holds the active Laser Squad design. Its prototyped flag is clear. |
| Base Change and Laser Squad highlight | Gaia's Landing starts on Colony Pod. The picker highlight moves to Laser Squad while the native project is still Colony Pod. |
| Picker OK | Base project 64 is now active. The panel shows Laser Squad and three turns remaining. The mineral store is 13. |
| MY2102, MY2103 | The mineral store advances to 14 and 15. No unit uses slot 64 and the prototyped flag remains clear. |
| MY2104 | The first Laser Squad appears at Gaia's Landing with native unit index 7 and home base 0. The mineral store is zero and the design's prototyped flag becomes true. The first vehicle prototype milestone opens. |
| Back and Close | Back reaches the milestone gallery. Close returns to the map, where the new unit is selected and the build message names Laser Squad. |

The [input](cases/design-workshop-first-production.json) and
[recording](observations/smacx-gog-2.0-design-workshop-first-production.json)
bind 15 checkpoints across two independently matching original runs. Each
checkpoint reads the roster, cities, and units of all seven factions.
The production picker highlight, base panel, milestone, and map notification
come from the rendered screens. The prototype flag, all unit identities,
home-base assignments, and mineral stock come from original native state.

This covers one first prototype from one starting city with its natural
store and income. Production prices in other contexts, build queues, hurrying,
repeat production, milestone animation and audio, and other prototype
effects remain outside this trace.

## Re-record

Use the same Wine, Windows Python helper and assets as the
[stock case](design-workshop-trace.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-first-production.json \
  --command 'python3 tools/behavior-tests/ui/workshop_production_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-production-raw' \
  --output /tmp/smac-workshop-production-observations.json --timeout 300
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_production_trace.py'
```
