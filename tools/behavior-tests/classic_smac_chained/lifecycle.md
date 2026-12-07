# Classic base lifecycle

The 768 cases in `classic-smac-chain-lifecycle` use the same synthetic cities, map tiles, factions, allocations, saved specialists and RNG seeds as the SMAX suite. Each case takes 15 checkpoints in one Classic memory image. Faction 2 owns the target at (12, 8) and a four-citizen HQ. Faction 1 owns an eight-citizen HQ and captures the target. Faction 3 observes. [Paired fixture and scope](../chained_scenarios/base-lifecycle.md)

| Checkpoints, in order | Classic execution and readbacks |
| --- | --- |
| `tile_nutrients`, `tile_minerals`, `tile_energy` | `resource_yield` at `0x4FD380` queries each resource on the tile at (14, 8), in whole units per turn. |
| `satellites`, `worked_land` | Inside `base_yield` at `0x4FD650`, a hook reads nutrient, mineral and energy intake at `0x4FD7BD` after satellite contributions. Return from the same call exposes the worked-tile mask, assigned specialist IDs, gross intake and terraforming weight. |
| `nutrients`, `minerals` | `base_nutrient` at `0x4FF0A0` and `base_minerals` at `0x4FF1E0` operate on the city's gross intake. Readbacks include nutrient consumption and surplus, mineral surplus and eco-damage. |
| `specialists`, `stockpile_entry`, `stockpile_exit`, `psych` | One call to `base_energy` at `0x500880` exposes the specialist income at `0x500E51`, city economy and mineral surplus at `0x501522` and `0x501555`, and the mood and final income on return. Income rows contain economy, psych and labs. Classic uses queue item −38 for Stockpile Energy. |
| `growth`, `happiness` | `base_growth` at `0x5044A0` runs through return, including any population change and recalculation. The trace retains population, food, talents, drones, box threshold when reached, growth events and popup keys. The happiness routine at `0x50AC50` runs to the riot decision or ordinary exit and reports the Golden Age and riot flags. |
| `plunder_quote`, `captured` | `steal_energy` at `0x5206E0` quotes the city in whole credits. `capture_base` at `0x520730` runs through its technology decision at `0x521A8A`. These checkpoints retain city coordinates, owner, population, installed facilities and both faction balances. Capture also records both factions' base counts. |

Each case starts with a 24 × 16 flat map and no vehicles. Completed improvements, orbital counts, production orders and allocation rates are fixture inputs. The original routines choose workers, assign jobs, process mood and growth, calculate plunder and determine facility survival. Presentation sinks and CRT thread storage come from the Classic growth and capture fixtures. Later riot effects, post-capture cleanup and movement to the captured base are outside the contract. [Growth and capture boundaries](../classic_smac_units_base/lifecycle.md)
