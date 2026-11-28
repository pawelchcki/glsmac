# Original Energy Banks locations and first-turn reserves

The original starts the seeded Gaian/Citizen
[opening fixture](../state_trace/ai-opening-contract.md). Menu and HQ
open Energy Banks in MY2101. The recorder closes the report, holds the
Scout, and advances one actual round through Turn Complete. It then
reopens Energy Banks in MY2102 and closes it. Two independent Alien
Crossfire 2.0 runs under Wine 11.20 agree at seven checkpoints.

Each open report measures 46 elements. These include the budget captions,
Summary and city budget panes, the labels and amounts for all five Summary
rows, lower expenditures and maintenance panes, seven report icons, and
Datalinks and Close. The row values are retained as glyph locations, and
the reserve figure is also read as a number and checked against the
original native faction value. The unscaled 1024 × 768 viewport uses a
top-left origin and exclusive right and bottom edges.

| Element | Painted bounds |
| --- | --- |
| Report and budget caption frames | [190, 6, 834, 503] and [193, 9, 831, 29] |
| Summary and city budget panes | [193, 54, 511, 500] and [514, 54, 831, 500] |
| Expenditures and maintenance panes | [7, 570, 242, 760] and [782, 570, 1017, 760] |
| Reserve digits | [492, 62, 504, 71] |
| Datalinks and Close | [265, 510, 511, 530] and [513, 510, 759, 530] |

The visible Gaian reserves increase from 11 to 12 across the same glyph
rectangle. The allocation caption changes from MY2101 to MY2102.
Every other measured report element agrees. The recorder retains native
reserves and the parsed world for all seven factions before and after
the round. Opening and closing the report leave those observed fields
unchanged within each turn.

This case covers one base and one ordinary income round. Loans, multiple
bases, purchases, alternate allocations, other viewport sizes and the
Datalinks action remain open. Raw frames stay private.

[Cases](cases/energy-banks-locations.json) ·
[Original observations](observations/smacx-gog-2.0-energy-banks-locations.json)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Set SMAC_UI_WINDOWS_PYTHON_ROOT to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/energy-banks-locations.json \
  --command 'python3 tools/behavior-tests/ui/energy_banks_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-energy-banks-raw' \
  --output /tmp/smac-energy-banks-locations.json --timeout 285 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_energy_banks_locations.py
```
