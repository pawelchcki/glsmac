# Original University growth and a new worked tile

This trace repeats the existing [farm/resource map and seven-faction Gaians/Citizen fixture](ai-rival-pods.md)
through MY2109. The original rules and faction files supply every start. The
recorder holds human units and uses Turn Complete without moving citizens or
changing city settings. The nine settled checkpoints read all original factions,
bases and units. Each checkpoint adds a University city record and the native
tiles selected by its worked mask.

## Observed growth

During native turn 8, the University base at (12, 8) begins `base_growth` with
population 1, worked mask `0b11`, and 21 stored nutrients. The original
population store sets population to 2 while the mask still reads `0b11`.
The nested `base_yield` recalculation commits mask `0b111`. Both citizens are
workers and the specialist count stays zero. The original's native offset tables
associate the retained bits with the center (12, 8) and worker tile (13, 7).
The new bit selects (14, 8).

| Native city field | Before growth | After growth |
| --- | ---: | ---: |
| Population | 1 | 2 |
| Workers | 1 | 2 |
| Nutrient intake | 5 | 8 |
| Nutrient consumption | 2 | 4 |
| Nutrient surplus | 3 | 4 |
| Stored nutrients | 21 | 4 |
| Mineral intake | 3 | 3 |
| Energy intake | 2 | 2 |

During the growth recalculation, the `resource_yield` calls for (14, 8) return
three nutrients, zero minerals, and zero energy at the original intake
accumulation site. Those amounts reconcile the city intake changes. The
nutrient consumption and surplus settle after the yield call. The next
independently read checkpoint agrees with the observed growth result.

## Observation

The pinned original debugger arms after Hold at MY2108. It checks the active
faction, current city slot and pointer, loaded call targets and return stacks,
and the exact original population and worked-mask stores. During the nested
growth yield call it reads the new tile's actual resource arguments and return
values alongside the original instructions that add them to city intake.
Bit-to-coordinate mapping comes from the loaded offset tables used by original
`base_yield` and is checked against the independent native map reader. The trace
measures this one city and ordinary growth. Candidate ranking and scores,
alternate resource conditions, other cities' decisions, and elapsed time remain
open.

Select `cases/ai-city-growth.json` with the [opening capture dependencies](ai-opening-contract.md#capture)
and use `-m state_trace.ai_city_growth_original` for the reference command.
The reference runner requires two matching independent launches. Keep raw
capture artifacts outside the checkout.
