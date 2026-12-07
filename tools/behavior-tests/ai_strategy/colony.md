# Colony sites, former orders and fleet upgrades

The suite records three original decisions. It asks for the value of one location, requests one former order on a specified tile, or offers a computer faction a particular fleet upgrade. Colony movement, selection among competing destinations, former pathfinding and proposal of a replacement design happen outside these calls.

## Colony location

The 888 `ai.strategy_colony_site.v1` cases call `world_site(x, y, water_mode)` at `0x005C4FD0`. The output `site_value` is the original integer in colonization-priority units. The cases include values 0 and 15.

The fixture uses a 24 × 16 staggered map with a uniform `background`. A ring of eight adjacent squares receives `ring` terrain and `ring_bonus`. The queried square receives `terrain` and its own `bonus`. The terrain profiles specify altitude, rainfall, rockiness and improvements. Tiles are visible, their improvement views match, and map seed and turn are explicit. Land uses region 1 and water uses region 65, with the respective region sizes initialized from the actual fixture tiles. Horizontal wrapping and flat edges are both covered. The original's read-only radius tables and nested resource and pod queries execute on this map. [Terrain profiles](world.py)

The optional base locations lie at offsets (+2, 0), (+4, +2), both, or (+8, 0). The fixture installs a size-one base and center flag at each in-bounds location. Other base-radius flags stay clear. Edits beyond a flat edge are clipped. The spacing matrix uses an interior query, the east edge of a flat map and the same edge with wrapping. `water_mode` supplies 0 or 1 to the third argument independently of the center tile.

On the rolling-center map with a river ring, adding nutrient deposits to the ring raises the recorded value from 4 to 15. On the flat eastern-edge fixture with a fungus ring and no nearby bases, turns 150 and 151 return 5 and 3.

## Former order

The 1,514 `ai.strategy_former_order.v1` cases call `can_terraform` at `0x00565320`. Its return selects an order. The observed codes are 0 (none), 4 (farm or kelp), 6 (mine or mining platform), 7 (solar collector or tidal harness), 8 (forest), 14 (remove fungus) and 20 (raise terrain).

A computer faction owns a size-four land base at (12, 8) and the target at (14, 8). Input `base_context` supplies base 0 or the sentinel −1. `land_option` passes the raw boolean fourth argument. `base_flags` selects the three native base-state bits 12–14. `surplus` supplies the stored nutrient surplus. `fungus_food` sets the faction's nutrient yield from fungus. Faction mineral and energy yields from fungus start at zero. `nearby_sea` supplies up to four additional shelf, platform or tidal-harness tiles around the base. The target's terrain and bonus are independent. Base facilities, projects and vehicle inventory start empty.

Bits 0–7 of `known_mask` supply synthetic prerequisites for farm, soil enricher, mine, solar, forest, remove fungus, plant fungus and raise terrain respectively. Land and sea variants share a prerequisite. Other former actions have disabled prerequisite rows. The executable makes the order choice, including the interaction of available tasks and existing improvements. The matrix includes all 256 masks on both rolling land and kelp. In the kelp fixture with one neighboring tidal harness and no mining platform, surplus 1 returns order 7 and surplus 2 returns order 6. Adding a platform at surplus 2 changes this result back to 7.

## Fleet upgrades

The 512 `ai_strategy.fleet_upgrade.v1` cases call `upgrade_prototype` at `0x004EFE80` on an offered pair of designs. The recorded result includes acceptance, treasury balances, all vehicles, prototype flags, counters and both base queues. The contract includes the actor's and rival's initial holdings and the credit boundary at which an offer is accepted. [Fleet-upgrade contract](upgrade.md)
