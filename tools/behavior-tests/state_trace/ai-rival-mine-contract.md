# Original Hive Mine assignment and completion

The original GOG SMACX 2.0 game runs the seven-faction Gaians/Citizen opening with seed 1 on the [40×80 farm/resource map](ai-rival-pods.md). The private Hive faction source adds a starting Formers and Centauri Ecology. The human player uses Hold and End Turn. The original AI supplies the observed movement, order, work and tile changes.

The Formers starts idle at the Hive base at `(1,3)` and reaches the farm tile `(2,2)` by MY2102. The Road bit appears between the settled MY2102 and MY2103 checkpoints. The native watcher arms after Hold at MY2103 when the actor is idle on its road and farm. The observed unit slot is 2 and owner slot is 2. The watcher verifies the loaded call and order-write edges and pairs the original work calls with their returns. The loaded original action table identifies Mine action `2` and tile item bit `0x10`.

| Native turn processed | Work counter before → after | Native result |
| --- | --- | --- |
| MY2103 → MY2104 | 0 → 2 | Work in progress |
| MY2104 → MY2105 | 2 → 4 | Work in progress |
| MY2105 → MY2106 | 4 → 6 | Work in progress |
| MY2106 → MY2107 | 6 → 8 | Work in progress |
| MY2107 → MY2108 | 8 → 10 | Work in progress |
| MY2108 → MY2109 | 10 → 12 | Work in progress |
| MY2109 → MY2110 | 12 → 14 | Work in progress |
| MY2110 → MY2111 | 14 → 0 | Mine completes |

The original AI assigns Mine order `6` on the first worked turn. Each work turn spends three movement thirds at `(2,2)`. On completion the original clears the order, resets the work counter, adds the Mine bit, and returns `1`. The independent settled map read confirms `0x20109406 → 0x20109416`. The Farm and Road remain present at the same world tile.

Eleven checkpoints retain all seven factions, their research and every unit and base. They include the native placement, terrain, ownership, visibility and item bits for the affected tile. The Mine is chosen and completed during the original AI turns. The unit and technology are declared startup inputs. The earlier Road is observed at settled checkpoints. Rendered Mine bounds and comparative AI terrain scoring remain open.

From `tools/behavior-tests`, use the pinned original with Wine and the supported Windows Python. Keep original game files, screenshots and raw event artifacts outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-rival-mine.json \
  --command 'python -m state_trace.ai_rival_mine_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-ai-mine' \
  --repeat 2 --timeout 480 --output /tmp/ai-rival-mine-observations.json
```

[Case](cases/ai-rival-mine.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-rival-mine.json)
