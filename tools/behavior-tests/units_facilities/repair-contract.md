# Unit repair phase and monolith healing

`units_facilities.repair.v1` contains 919 faction repair-phase calls and 160 monolith encounters on GOG Alien Crossfire 2.0. Each input starts a fresh Unicorn fixture. Both actions start at the original function entry. Every reported vehicle field comes from memory at the named checkpoint. The recorder accepted two identical independent runs for all 1,079 cases.

## Inputs and fixture

The human in faction slot 1 owns vehicle 0 at (2, 0). Vehicle 1 belongs to faction 2 at (0, 2) and serves as a read-only control. The fixture uses synthetic conventional land, sea and air designs, the native Mind Worm, Isle and Locust prototype slots, the Colony Pod slot, and all three Battle Ogre slots. Prototype slots, triad, reactor and weapon offense define these fixtures. Component costs and loadout legality are outside the contract. The input damage is an integer number of damage points already taken. For reactors 1–4 the matrix covers every live damage value from zero through 9, 19, 29 and 39 respectively.

* **Faction phase.** Turn 1, eight staggered positions on a 4×4 map, two vehicles, faction 7 viewing and faction 1 human. The input selects field, fungus, deep fungus, bunker, airbase, monolith tile, base or rioting base. Deep fungus uses a deep ocean elevation. Other sea-unit fixtures use shelf elevation and the remaining units use land elevation. Territory ownership, moved state and sentry order are independently controlled. The optional local facility goes in base slot 0 on the unit square. Each named Secret Project can belong to a separate own or rival base. Other relevant projects are absent. Sentry has a zero waypoint timer. There are no stacked transports. The unit and faction fixtures seed nonzero values for the previous movement, iteration count, flags and orbital defense deployment counter.
* **Monolith action.** The harness directly invokes the encounter for vehicle 0. The viewer is the owning human. The always-inspect preference is enabled. The prior monolith-upgrade bit, sentry order and multiplayer-active flag are explicit controls. All seven factions have empty AI site records. The entry presumes the encounter has already been dispatched. Movement to the monolith and the dispatch eligibility test precede this contract.

## Checkpoints

The repair phase completes its vehicle processing and redraw scan. Execution stops before the Windows message pump. The reference reports remaining damage, order, owner, raw state and flags, moves spent, iteration count and the faction's deployed orbital-defense count. The rival's vehicle fields are reported on every action.

The monolith action stops at the first original instruction corresponding to one of three outcomes. `before_unit_skip` is immediately before the post-healing skip call. `before_upgrade` is entry to the healthy combat-unit upgrade path. `encounter_exit` is the epilogue reached on early exit. State at those points excludes later movement, promotion, map redraw, prompts, monolith disappearance and audio. The monolith rows with the multiplayer-active flag set measure this local decision with that global set. They do not execute a network session.

## Recorded witnesses

| Fixture | Recorded result |
| --- | --- |
| Reactor 2, neutral open ground, sentry, starting damage 4 / 5 / 6 / 7 | Remaining damage 4 / 4 / 4 / 5 and orders 1 / 0 / 0 / 1 |
| Mind Worm with 9 damage, fungus / deep fungus, neutral territory | Remaining damage 7 / 8 |
| Reactor 4, 39 damage, friendly land base, conventional ground unit, Command Center / Naval Yard | Remaining damage 0 / 27 |
| Same reactor and damage, native worm in friendly Biology Lab base, ordinary / rioting | Remaining damage 0 / 31 |
| Reactor 2 ground unit with 17 damage on neutral open ground, owned / rival Nano Factory | Remaining damage 0 / 15 |
| Ordinary land design with 9 damage on a monolith tile during upkeep / dispatched to the encounter | Remaining damage 8 / 0 |
| Battle Ogre Mk III dispatched with 39 damage | Encounter exit with 39 damage |

Read the [case inputs](../cases/units-facilities-repair.json) alongside the [recorded outputs](../observations/smacx-gog-2.0-units-facilities-repair.json) for the complete matrix.
