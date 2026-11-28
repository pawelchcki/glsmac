# Original Peacekeeper Road and Solar Collector work

The original GOG SMACX 2.0 game runs the Gaians/Citizen opening with seed 1 and the stock seven factions on the [40×80 farm/resource map](ai-rival-pods.md). The private scenario adds one Formers and Centauri Ecology to the Peacekeeper source before startup. All orders, movement, work counters and tile changes after startup come from ordinary original turns. The human player holds its units and presses End Turn.

The Formers starts idle at `(14,60)` and reaches its own farm tile `(15,59)` by MY2102. The observer arms at this position after Hold. It pairs the original unit action and terrain work calls, validates the native order writes for Road and Solar Collector, and reads the unit's location and the map's tile items at each edge. The loaded original definitions give Road action `5` and bit `0x04`, then Solar Collector action `3` and bit `0x40`.

| Native turn processed | AI work order | Work counter before → after | Tile items after work |
| --- | --- | --- | --- |
| MY2102 → MY2103 | Road, code 9 | 0 → 0 | `0x20109406` |
| MY2103 → MY2104 | Solar Collector, code 7 | 0 → 2 | `0x20109406` |
| MY2104 → MY2105 | Solar Collector, code 7 | 2 → 4 | `0x20109406` |
| MY2105 → MY2106 | Solar Collector, code 7 | 4 → 6 | `0x20109406` |
| MY2106 → MY2107 | Solar Collector, code 7 | 6 → 0 | `0x20109446` |

At Road completion the original clears the order and adds just the Road bit to `0x20109402`. In the following native turn the AI assigns Solar Collector at the same tile. Solar completion clears the order and adds only the Solar bit, preserving the Road and Farm. Both native completion calls return 1. The original spends three movement thirds in each of the five work turns, and the unit remains at `(15,59)` throughout those turns. The first arrival is observed at settled checkpoints.

All seven checkpoints retain every player's research, bases and units. An independent native map read confirms the affected land tile, territory owner, visibility mask and item bits. The captured location is a world tile. Rendered improvement bounds, the original scoring of alternative orders, and other terrain actions remain open.

From `tools/behavior-tests`, run two fresh original games with Wine and the supported Windows Python. Keep installed game files, screenshots and raw debugger streams outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-rival-infrastructure.json \
  --command 'python -m state_trace.ai_rival_infrastructure_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-ai-infrastructure' \
  --repeat 2 --timeout 480 --output /tmp/ai-rival-infrastructure-observations.json
```

[Case](cases/ai-rival-infrastructure.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-rival-infrastructure.json)
