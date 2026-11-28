# Original rival Colony Pod production and travel

This case uses a separate synthetic 40×80 map with the original
Gaians/Citizen setup and CRT/game seed 1. The map file declares farms
on all tiles, mineral resources on the seven known first-city tiles
and nutrient resources on the other 1,593 tiles. It also supplies a
rainy input bit. After actual Load Map File and first-city setup,
the recorder reads all 1,600 native tiles. It finds 1,600 farms,
seven mineral resources at the actual first bases, 1,593 nutrient
resources, and zero retained rainy bits.

The driver holds ready human units, advances through the original Turn
Complete control and handles the known original research prompts. Its
Biogenetics Monuments handling verifies the rendered title and Back label
before returning to the overview and closing it. Two independent
GOG Alien Crossfire 2.0 runs under Wine 11.20 agree at eight exported
checkpoints. Each selected checkpoint includes all seven factions, every
vehicle and base, home indices, base stocks and projects, and native
research state. The stock arid map and its [separate evidence](ai-rival-expansion-stock.md)
use the same seed.

## Production and homes

Three original rival Colony Pod records appear across MY2109 and MY2110.
Their native home slots identify the bases that held the Colony Pod
project the preceding year. Each home changes from population 2 to 1
across its observed completion boundary.

| Rival | First observed | Home tile and native slot | First observed Pod tile | Home minerals before → after | Home project after |
| --- | --- | --- | --- | --- | --- |
| Hive | MY2109 | (1, 3), slot 1 | (1, 5) | 26 → 2 | Colony Pod |
| University | MY2110 | (12, 8), slot 2 | (12, 10) | 29 → 2 | Scout Patrol |
| Peacekeepers | MY2110 | (14, 60), slot 6 | (14, 62) | 29 → 2 | Scout Patrol |

The first sampled native coordinates are the settled human-phase
endpoints. The trace measures each Pod after the original has advanced
the year.

## Initial routes

| Mission Year | Hive | University | Peacekeepers |
| --- | --- | --- | --- |
| 2109 | (1, 5) | — | — |
| 2110 | (1, 7) | (12, 10) | (14, 62) |
| 2111 | (1, 9) | (12, 12) | (14, 64) |
| 2112 | (1, 11) | (12, 14) | (12, 64) |
| 2113 | (1, 13) | (12, 16) | (10, 64) |
| 2114 | (1, 15) | (12, 18) | (8, 64) |

Each route keeps its native vehicle slot, owner, design, and home index
through the accepted checkpoints. Each observed Pod has order code 0,
three movement thirds spent and zero damage. The seven starting base identities
and positions persist. Actual founding remains open. A private pilot
on the same map reached MY2140 and still observed seven bases.
That longer run is a diagnostic outside the repeat-backed checkpoints.
Intermediate movement, site evaluation and eligibility also remain open.
The map builder and exported observations are synthetic input and
measurements. Original screenshots stay private.

[Cases](cases/ai-rival-pods.json) ·
[Original observations](observations/smacx-gog-2.0-ai-rival-pods.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data
and Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-rival-pods.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/ai_rival_pods_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ai-rival-pods-raw' \
  --output /tmp/smac-ai-rival-pods.json --timeout 360
python3 -m unittest discover -s tools/behavior-tests -p test_ai_rival_pods_reference.py
```
