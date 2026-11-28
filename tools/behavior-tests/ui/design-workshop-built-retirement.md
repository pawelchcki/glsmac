# Original Workshop Retire for a built Laser Squad

This case replays the [first Laser Squad production](design-workshop-first-production.md)
through closing the vehicle prototype gallery. The GOG Alien Crossfire
2.0 executable runs the seeded Applied Physics Gaian fixture with its
natural mineral stock. In MY2104, the prototyped Laser Squad design
occupies slot 64, its first unit is runtime 7 with home base 0, and
Gaia's Landing still has project 64 active with an empty waiting queue.

| Original controls | Observed result |
| --- | --- |
| Select the built Laser Squad and click Retire | The Workshop shows one active unit and one in production. The Chief Engineer warns that one unit of the design will be disbanded. The dialog opens with “Never mind” selected and also shows the retirement choice and OK. |
| Enter on “Never mind” | The Workshop reappears with the same design, built unit, active project, queue and treasury. |
| Retire again, then Down | The same warning reopens on “Never mind”. Down highlights the retirement choice. The recorded world remains the same until confirmation. |
| Enter on the retirement choice | The active design and existing Laser Squad disappear. The Workshop reuses slot 64 for a new Hand Weapons draft. Gaia's Landing changes the current project from native ID 64 to signed ID `-69`. Mineral stock remains zero, the waiting queue stays empty, and the Gaian treasury stays at 14. |
| Done | The map displays Stockpile Energy under Gaia's Landing. The remaining Scout Patrol appears in the unit panel, and the native map selection has no active unit. The year is still MY2104. |

The [recording](observations/smacx-gog-2.0-design-workshop-built-retirement.json)
contains nine checkpoints and 94 viewport measurements in each of two
fresh matching original runs. It captures the world and all seven
treasuries at every checkpoint. Confirming retirement changes the
recorded world only by removing the built Laser Squad and replacing
Gaia's Landing's active project. The trace compares native state to the
Workshop preview, warning and highlighted choice, and the painted map
project and treasury. Measurements use the original 1024 × 768
viewport with an upper-left origin and exclusive right and bottom
edges. Raw original screenshots stay private.

This covers one built unit and one active project with an empty waiting
queue. Multiple units, cities or waiting entries, and subsequent production
or treasury behavior remain untested.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-built-retirement.json \
  --command 'python3 -m ui.workshop_built_retirement_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-built-retire-raw' \
  --output /tmp/smac-built-retire-observations.json --timeout 420 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_built_retirement.py'
```
