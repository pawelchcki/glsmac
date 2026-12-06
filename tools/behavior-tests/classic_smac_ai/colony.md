# Classic colony sites, former orders and fleet upgrades

The suite records 2,914 decisions from Classic SMAC. The generator uses the same public case IDs, algorithms and inputs as the Alien Crossfire archive. Every case starts with a fresh CPU and memory snapshot. The adapter observes complete returns from the original entries. The fixed site, former target and offered pair of designs bound this contract. Choosing colony destinations, moving units and proposing upgrades remain outside its scope. [Shared input definitions](../ai_strategy/colony.md) · [Classic adapter](colony_original.py)

| Decision | Classic entry | Cases | Recorded output |
| --- | --- | ---: | --- |
| Colony location | `world_site(x, y)` at `0x5DCF80` | 888 | Integer location value in colonization-priority units |
| Former order | `can_terraform` at `0x57B8F0` | 1,514 | Selected integer order code for the specified target |
| Fleet upgrade | `upgrade_prototype` at `0x504FE0` | 512 | Acceptance, credits, design flags, all vehicles, counters and build queues |

## Colony location

The 24 × 16 staggered board has a uniform background, eight edited neighbors and a separately edited center. The fixture controls tile climate, terrain, improvements, deposits, actual region sizes, seed, turn, clipping or horizontal wrapping, and up to two size-one bases. The near and outer bases lie at offsets (+2, 0) and (+4, +2). The far layout uses (+8, 0). [Terrain profiles](../ai_strategy/world.py)

Classic takes two coordinates. Alien Crossfire also takes a water-mode argument. The Classic generator retains the requested SMAX mode as a label on each paired map. With the mode off, all 540 scores match. With it on, 287 of 348 maps receive equal scores and 61 receive different scores. The checked-in grid contains 336 maps submitted under both labels. All 336 give the same Classic score under either label, while 57 change in SMAX. Four additional differences occur on shelf centers surrounded by shelf. With no ring deposit the Classic and SMAX water scores are 1 and 7. With a nutrient deposit they are 7 and 15.

A supplementary repeat-2 control reran all 348 water-labeled maps in SMAX with only the water flag set to false. All 348 scores matched their archived Classic scores. The matrix counts use only the two published archives.

## Former order

The target lies at (14, 8), adjacent to the acting computer faction’s size-four base at (12, 8). The base ID or −1 sentinel, the fourth argument, three base flags, stored nutrient surplus, faction fungus yield, nearby sea improvements and target deposits are explicit. Each bit of the eight-bit technology mask enables one task group, with matched land and sea prerequisites. Classic uses 304-byte base records and stores nutrient surplus at offset 204.

All 1,514 selected orders match. Returned codes are 0 (none), 4 (farm or kelp), 6 (mine or mining platform), 7 (solar collector or tidal harness), 8 (forest), 14 (remove fungus) and 20 (raise terrain). On kelp with one neighboring tidal harness, surplus 1 returns 7 and surplus 2 returns 6. Adding a platform at surplus 2 returns 7.

## Fleet upgrade

The acting computer faction receives one proposed replacement for a predefined or custom design. Its roster contains 0–4 source vehicles plus a target-design control. The human rival owns another source vehicle. Each faction has a base with ordered queue entries for the source, a facility, the target and the source. Inputs vary energy credits, costs in mineral rows, human ranking and difficulty, faction priorities, plan, prototype status, Nano Factory ownership, trained abilities and initial morale. [Shared fleet contract](../ai_strategy/upgrade.md) · [Classic fixture and readback](colony_upgrade.py)

All 512 complete outputs match. Both executables accepted 250 offers and declined 262. In the one-source-vehicle, two-row fixture the actor declines at 151 credits and accepts at 152. After acceptance the actor has 132 credits, both source queue entries hold the replacement, and the human retains its starting credits, vehicle and queue.
