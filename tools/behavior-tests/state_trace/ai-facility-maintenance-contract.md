# Original rival facility maintenance debit

The original GOG SMACX 2.0 game runs the [stock arid Gaians/Citizen opening](ai-rival-expansion-stock.md) with seed 1 and all seven factions. The paired control retains the original installation state. In the other case the fixture sets only the native Recreation Commons installation bit at The Hive `(1,3)` after the human Hold action. The stock faction grants remain in place. The human then uses ordinary End Turn twice in both cases.

The first opponent round queries cost `1` for the declared Recreation Commons in the budget calculation. That query leaves both the Hive treasury and paid-maintenance counter unchanged. In the second opponent round the original charges its first observed per-base maintenance fee. The Hive enters the verified base-upkeep call with 11 credits. The original Treasury write debits one credit for Recreation Commons, followed by the maintenance ledger write from `0` to `1`.

| Original installed facility | Owner and tile | Loaded nominal fee | Native charged fee |
| --- | --- | ---: | ---: |
| Headquarters | Hive `(1,3)` and University `(12,8)` | 0 | 0 |
| Perimeter Defense, faction grant | Hive `(1,3)` | 0 | 0 |
| Recreation Commons, declared only in the second case | Hive `(1,3)` | 1 | 1 |
| Network Node, faction grant | University `(12,8)` | 1 | 0 |

The original reads an installed Network Node and quotes zero for the University despite the nominal rule cost. The adapter independently reads the faction's facility grant and the loaded rule table. The staged Recreation Commons has no faction grant. The stock Hive retains 11 credits at the corresponding MY2103 checkpoint, while the Hive in the declared case retains 10.

Five checkpoints per case record all seven players, their research, units, bases, native installed facility IDs and faction treasury and maintenance-counter values. The cases match on the remaining observed settled world fields. The watched facilities are bound to their original base coordinates and verified active owner. Facility construction, rendered facility bounds and maintenance with inadequate funds are outside this case.

From `tools/behavior-tests`, record two fresh observations of each case under Wine and the supported Windows Python. Keep the original game files, raw debugger stream and screenshots outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-facility-maintenance.json \
  --command 'python -m state_trace.ai_facility_maintenance_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-facility-maintenance' \
  --repeat 2 --timeout 480 --output /tmp/ai-facility-maintenance-observations.json
```

[Cases](cases/ai-facility-maintenance.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-facility-maintenance.json)
