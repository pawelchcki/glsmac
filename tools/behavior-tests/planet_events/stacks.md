# Vehicle stacks, tile transfers, sensors and unit availability

`planet_events.stack_and_sensor.v1` executes complete original helpers against a restored copy of the verified PE. Each independent case starts from the same CPU and writable memory snapshot. Calls within a transfer share memory. [Cases](../cases/planet-events-stacks.json) · [Observations](../observations/smacx-gog-2.0-planet-events-stacks.json)

## Stack queries and transfers

The 876 transfer fixtures use a 16 × 8 map in doubled coordinates. The two sites are (0, 0) and (15, 7). The ordered `source` and `destination` arrays give vehicle slots from head to tail. Together they contain every live slot exactly once. Each vehicle has a faction (0 is wild), a design index and a stored morale grade. The matrices include every link ordering and move position in a four-vehicle world, 12-vehicle worlds with mixed owners, and singleton sources with occupied or empty destination tiles. Some cases drop the unit back onto the source tile. A set base bit is a tile flag in this fixture. Base lifecycle and conquest are outside the transfer.

The designs are synthetic, predefined slots 1–6. The table gives signed weapon/armor ratings, raw ability flags, cost rows, plan ID, carry capacity and missile status. Reactor level is fixed at 1. The Clean Reactor bit is a special ability.

| Design index | Triad | Weapon | Armor | Abilities (hex) | Cost | Plan | Capacity | Missile |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | land | 1 | 1 | 0 | 1 | 0 | 0 | no |
| 1 | sea | −1 | −1 | 8000 | 8 | 2 | 4 | no |
| 2 | air | 12 | 3 | 10000 | 127 | 1 | 0 | no |
| 3 | land | 0 | 4 | 18000 | 16 | 6 | 0 | no |
| 4 | sea | 4 | 2 | 1000 | 21 | 7 | 6 | no |
| 5 | air | 99 | 1 | 8000 | 64 | 3 | 0 | yes |

Before the move the adapter calls `stack_check` from the moving vehicle's slot, including middle and tail slots. Twelve calls measure owner and triad counts, signed weapon and armor sums, three ability counts (Heavy Artillery, Clean Reactor and Polymorphic Encryption), cost sum, transport balance and missile count. The owner filter is −1 for all or 0–7 for a slot. The original performs the traversal and aggregation, including native cargo capacity checks and the ability checks. In a split-owner nine-unit source, the owner-7 queries counted five units. Changing their grade from 0 to 6 changed that stack's transport balance from 0 to 12.

The adapter calls `veh_lift` then `veh_drop`. Before the lift, after the lift, and after the drop it records the complete vehicle array as `[x, y, next_slot, previous_slot]`. At each step it also records both `veh_at` return values, both tile item masks and raw occupant bytes, and the lifted ID and origin globals. A missing slot is −1. Tile occupant bytes preserve their upper nibble through the transfer. Empty initial tiles have lower nibble 15. When a faction-7 sea unit was dropped onto an empty non-base tile, the destination item word became 1,048,578. In a matching base-flagged fixture the item word became 1,048,579 and the initial occupant byte was retained. The transfer helpers manipulate stack membership. Pathfinding, transport boarding orders, combat and permission to initiate movement are outside these calls.

## Sensor sources

The 711 sensor cases call `is_sensor(x,y)` with a raw tile improvement mask, flat or wrapped geometry and an ordered list of bases with independently installed Geosynchronous Survey Pods. The output preserves the original return code and the distance cache from the nearest-base search. The cache starts at −1. Direct sensor tiles return 1, surveyed cases can return 2, and cases without an effective source return 0.

The suite visits all 64 valid coordinates against bases at each of two opposite edges. Two-base cases exercise equal-distance ties, reversed record order, independent facilities and an explicit tile sensor. With the query at (0, 0), bases at (0, 2) and (2, 0), and a survey pod only at the first geographic site, reversing the input order changed the sensor return from 0 to 2. The distance cache was 1 both times.

The same suite includes [prototype and component availability](designs.md) and [terraforming action and site decisions](placements.md). Existing tables cover [ability-adjusted prototype cost](../world_rules/world-design-costs-contract.md), [reactor selection](../ai_mapgen/design.md) and [individual expansion ability checks](../smax_expansion/factions.md).
